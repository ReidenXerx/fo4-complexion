#pragma once

namespace CX::Pad
{
	// The gamepad for the overlay window (C-19, 0.1.15: Dudu 12-22, "all our mods gamepad friendly"). The window is
	// registered without the menu input context (0x8 once left a Silhouette player unable to click anything), so the
	// game never hands its movie the pad's menu controls -- Quartermaster's window had the same gap (QM 1.0.7). Every
	// key, mouse and pad event passes MenuControls first, menu or not: while the window is open the pad's buttons and
	// the left stick go to the panel as its controls, and the game's own pad buttons (B opens the Pip-Boy) do not see
	// them. Ported from Quartermaster's Pad.cpp; the open state comes from a MenuOpenCloseEvent sink, never from
	// UI::GetMenuOpen per event (the Tacticool scar: a per-frame menu reference tore the menu down in a plugin's tick).
	void Install();
}
