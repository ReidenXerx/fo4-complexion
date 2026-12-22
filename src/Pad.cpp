#include "Pad.h"

namespace CX::Pad
{
	namespace
	{
		using InputFn = void(RE::BSInputEventReceiver*, const RE::InputEvent*);
		std::atomic<InputFn*> g_original{ nullptr };

		constexpr auto kMenu = "ComplexionMenu"sv;
		std::atomic<bool> g_open{ false };

		class Watch final : public RE::BSTEventSink<RE::MenuOpenCloseEvent>
		{
		public:
			RE::BSEventNotifyControl ProcessEvent(const RE::MenuOpenCloseEvent& a_event, RE::BSTEventSource<RE::MenuOpenCloseEvent>*) override
			{
				if (a_event.menuName == kMenu) {
					g_open.store(a_event.opening, std::memory_order_relaxed);
				}
				return RE::BSEventNotifyControl::kContinue;
			}
		};
		Watch g_watch;

		// The left stick: a push past the dead zone is one step, held it repeats (the Pip-Boy's pace).
		constexpr float  kStickOn = 0.55F;
		constexpr float  kStickOff = 0.35F;
		constexpr double kFirstRepeat = 0.40;
		constexpr double kRepeat = 0.16;
		std::string_view g_stickDir;
		double           g_stickNext = 0.0;

		double Now()
		{
			return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
		}

		// A pad button's XInput mask (the triggers are 9 and 10) as the panel's control name.
		std::string_view ControlOf(std::uint32_t a_mask)
		{
			switch (a_mask) {
			case 0x0001: return "Up"sv;
			case 0x0002: return "Down"sv;
			case 0x0004: return "Left"sv;
			case 0x0008: return "Right"sv;
			case 0x0020: return "Back"sv;
			case 0x0040: return "LThumb"sv;
			case 0x0080: return "RThumb"sv;
			case 0x1000: return "Accept"sv;
			case 0x2000: return "Cancel"sv;
			case 0x4000: return "XButton"sv;
			case 0x8000: return "YButton"sv;
			case 0x0100: return "LShoulder"sv;
			case 0x0200: return "RShoulder"sv;
			case 0x0009: return "LTrigger"sv;
			case 0x000A: return "RTrigger"sv;
			default:     return {};
			}
		}

		// To the panel on the UI thread: Menu_mc.PadEvent(control). Only on a pad event while the window is open.
		void Send(std::string_view a_control)
		{
			const auto* tasks = F4SE::GetTaskInterface();
			if (!tasks) {
				return;
			}
			tasks->AddUITask([control = std::string{ a_control }] {
				const auto* ui = RE::UI::GetSingleton();
				const auto  menu = ui ? ui->GetMenu(RE::BSFixedString{ kMenu }) : nullptr;
				if (!menu || !menu->menuObj.IsObject()) {
					return;
				}
				const RE::Scaleform::GFx::Value arg{ control.c_str() };
				menu->menuObj.Invoke("PadEvent", nullptr, &arg, 1);
			});
		}

		void Stick(const RE::ThumbstickEvent& a_stick)
		{
			const float x = a_stick.xValue;
			const float y = a_stick.yValue;
			std::string_view dir;
			if (std::max(std::abs(x), std::abs(y)) >= (g_stickDir.empty() ? kStickOn : kStickOff)) {
				dir = std::abs(y) >= std::abs(x) ? (y > 0 ? "Up"sv : "Down"sv) : (x > 0 ? "Right"sv : "Left"sv);
			}
			const double now = Now();
			if (dir != g_stickDir) {
				g_stickDir = dir;
				if (!dir.empty()) {
					Send(dir);
					g_stickNext = now + kFirstRepeat;
				}
			} else if (!dir.empty() && now >= g_stickNext) {
				Send(dir);
				g_stickNext = now + kRepeat;
			}
		}

		// The window owns the pad while it is open: the game's controls never see its buttons (B would open the
		// Pip-Boy over it, as in Quartermaster 1.6.2), and a button pressed while it was open stays the window's until
		// it is let go, even if the window closed on it (the Pip-Boy opens on B's release). Start is left to the game:
		// the pause menu is how a player leaves anything.
		constexpr std::uint32_t kStart = 0x0010;
		std::uint32_t           g_eat = 0;  // masks pressed while open, eaten until released

		std::uint32_t PadMask(const RE::InputEvent* a_event)
		{
			const auto* button = a_event->As<RE::ButtonEvent>();
			if (!button || button->device.get() != RE::INPUT_DEVICE::kGamepad) {
				return 0;
			}
			return static_cast<std::uint32_t>(button->idCode) & 0xFFFF;
		}

		void Hook(RE::BSInputEventReceiver* a_this, const RE::InputEvent* a_queue)
		{
			const bool open = g_open.load(std::memory_order_relaxed);
			if (a_queue && open) {
				for (auto* e = a_queue; e; e = e->next) {
					if (const auto* button = e->As<RE::ButtonEvent>()) {
						if (button->device.get() == RE::INPUT_DEVICE::kGamepad && button->QJustPressed()) {
							if (const auto control = ControlOf(static_cast<std::uint32_t>(button->idCode) & 0xFFFF); !control.empty()) {
								Send(control);
							}
						}
					} else if (const auto* stick = e->As<RE::ThumbstickEvent>()) {
						if (stick->idCode == RE::ThumbstickEvent::kLeft) {
							Stick(*stick);
						}
					}
				}
			} else {
				g_stickDir = {};
			}
			auto* original = g_original.load(std::memory_order_acquire);
			if (!original) {
				return;
			}
			if (!a_queue || (!open && !g_eat)) {
				original(a_this, a_queue);
				return;
			}
			// Unlink the window's pad buttons from the queue for the game's controls only, and link them back after:
			// the queue is the game's.
			const RE::InputEvent* head = a_queue;
			std::vector<std::pair<RE::InputEvent*, RE::InputEvent*>> relink;  // (event before it, it)
			std::uint32_t released = 0;
			RE::InputEvent* prev = nullptr;
			for (auto* e = const_cast<RE::InputEvent*>(a_queue); e;) {
				auto* next = e->next;
				const auto mask = PadMask(e);
				bool eat = false;
				if (mask && mask != kStart) {
					const bool down = e->As<RE::ButtonEvent>()->value != 0.0F;
					if (open) {
						eat = true;
						if (down) {
							g_eat |= mask;
						}
					} else {
						eat = (g_eat & mask) != 0;
					}
					if (!down) {
						released |= mask;
					}
				}
				if (eat) {
					if (prev) {
						relink.emplace_back(prev, e);
						prev->next = next;
					} else {
						head = next;
					}
				} else {
					prev = e;
				}
				e = next;
			}
			g_eat &= ~released;
			if (head) {
				original(a_this, head);
			}
			for (auto it = relink.rbegin(); it != relink.rend(); ++it) {
				it->first->next = it->second;
			}
		}
	}

	void Install()
	{
		if (g_original.load()) {
			return;
		}
		auto* ui = RE::UI::GetSingleton();
		auto* controls = RE::MenuControls::GetSingleton();
		if (!ui || !controls) {
			logger::warn("pad: the game's UI or menu controls are missing - the window takes the mouse and keyboard only");
			return;
		}
		ui->RegisterSink<RE::MenuOpenCloseEvent>(&g_watch);
		// MenuControls' receiver vtable, slot 0, as VATS Bullets and Quartermaster: the original is stored BEFORE the
		// slot is written (an event landing in that gap called address 0 there, VATS Bullets 1.0.6).
		REL::Relocation<std::uintptr_t> vtbl{ *reinterpret_cast<std::uintptr_t*>(static_cast<RE::BSInputEventReceiver*>(controls)) };
		g_original.store(*reinterpret_cast<InputFn**>(vtbl.address()), std::memory_order_release);
		vtbl.write_vfunc(0, &Hook);
		logger::info("pad: the overlay window reads the gamepad");
	}
}
