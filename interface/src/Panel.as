package {
	import flash.display.Loader;
	import flash.display.LoaderInfo;
	import flash.display.MovieClip;
	import flash.display.Shape;
	import flash.display.Sprite;
	import flash.events.Event;
	import flash.events.IOErrorEvent;
	import flash.events.KeyboardEvent;
	import flash.events.MouseEvent;
	import flash.geom.Rectangle;
	import flash.net.URLRequest;
	import flash.text.TextField;
	import flash.text.TextFieldAutoSize;
	import flash.text.TextFieldType;
	import flash.text.TextFormat;
	import flash.utils.getTimer;
	import scaleform.gfx.Extensions;

	// C-19: the overlay window's panel, ported from Silhouette's picker (S-79). Whose skin (an NPC the player aimed
	// at, or the player), the overlays by category -- each with its picture when it is one of Complexion's own --
	// a search, and which are on them. A click puts an overlay on or takes it off, live; Random rolls a look,
	// Clear takes every one of Complexion's off; Apply keeps it; Cancel, Esc or closing puts back what they had.
	// The bridge script does the work: it fills the panel through UI.Invoke ("root1.Menu_mc.<function>") and
	// hears every choice as an external event. The plugin pages and searches (the lists run to thousands), so the
	// panel asks for one page at a time.
	//
	// Pictures: tools/paint/thumbs.py draws Complexion's own templates into atlases per sex,
	// Data/Textures/Complexion/Thumbs<Sex>_<build>_<n>.dds, each cell a close-up of the mark; the plugin says
	// which atlas and cell. F4SE's MountImage gives an atlas to Scaleform as img://<name>; a card shows its cell
	// through a mask. Other packs' overlays have no picture (C-8: their art is not ours to render and ship).
	public dynamic class Panel extends MovieClip {
		private static const MENU:String = "ComplexionMenu";
		private static const X:Number = 760;
		private static const Y:Number = 10;
		private static const W:Number = 504;
		private static const COLS:int = 5;
		private static const ROWS:int = 3;
		private static const PER:int = COLS * ROWS;   // the bridge's WindowPer
		private static const CELL:Number = 128;       // one cell of an atlas, in pixels (square)
		private static const ATLAS_COLS:int = 32;     // 4096 / 128: one atlas a sex (tools/paint/thumbs.py)
		private static const PIC:Number = 0.66;       // cells drawn at this scale
		private static const CARD_W:Number = 94;
		private static const CARD_H:Number = 122;
		private static const GRID_Y:Number = Y + 218;
		private static const H:Number = GRID_Y - Y + ROWS * (CARD_H + 6) + 92;   // the panel's height
		private static const EDGE:Number = 16;        // room kept between the panel and the screen's right edge
		private static const GAME_FONT:String = "$MAIN_Font";
		private static const CATS:Array = ["on", "all", "skin", "hair", "scars", "tattoos", "rough", "paint", "nails"];
		private static const CAT_NAMES:Array = ["On them", "All", "Skin", "Hair", "Scars", "Tattoos", "Rough", "Paint", "Nails"];

		private var _f4se:Object;
		private var _ready:Boolean = false;
		private var _cat:int = 0;
		private var _page:int = 0;
		private var _total:int = 0;
		private var _count:int = 0;            // how many of Complexion's are on them
		private var _items:Array = [];          // the page shown: {key, label, kind, on, atlas, cell}
		private var _focus:int = -1;            // the card the keys and the gamepad are on
		private var _canThem:Boolean = false;
		private var _mode:String = "";
		private var _sex:String = "";
		private var _build:String = "";
		private var _mounted:Object = {};       // atlas number -> img:// name, "" when it could not be mounted
		private var _busy:Boolean = false;      // a Them / Me switch is loading
		private var _closing:Boolean = false;
		private var _closingAt:int = 0;
		private var _readyAt:int = 0;
		private var _ask:int = 0;               // the number of the page question asked last: older answers drop
		private var _wheelAt:int = -1000;       // the last wheel notch heard, and the last one that turned a page
		private var _wheelTurnAt:int = -1000;
		private var _clickables:Array = [];
		private var _actAt:int = -1000;         // the last click acted on: the same click arrives more than one way
		private var _searchLeftAt:int = -1000;  // Esc / Enter that left the search: not also Cancel / Accept
		private var _padSeen:Boolean = false;   // the DLL passes the pad (PadEvent): its controls come only that way

		// 0.1.16: the pad's search keyboard (Wiki Framework 1.0.1's): D-pad Up past the top row opens it. Rows of ten;
		// the last row is SPACE (0-3), DEL (4-6), DONE (7-9). Drawn only: the mouse has a real keyboard.
		private static const KB_ROWS:Array = ["abcdefghij", "klmnopqrst", "uvwxyz0123", "456789-'.&"];
		private static const KB_KEY:Number = 32;
		private var _kb:Sprite;
		private var _kbCursor:Shape;
		private var _kbOpen:Boolean = false;
		private var _kbRow:int = 0;
		private var _kbCol:int = 0;

		private var _title:TextField;
		private var _status:TextField;
		private var _countText:TextField;
		private var _pageText:TextField;
		private var _search:TextField;
		private var _searchHint:TextField;
		private var _cards:Array = [];
		private var _chips:Array = [];
		private var _them:Sprite;
		private var _me:Sprite;

		public function Panel() {
			graphics.lineStyle(2, 0xFFFFFF, 0.6);
			graphics.beginFill(0x000000, 0.85);
			graphics.drawRect(X, Y, W, H);
			graphics.endFill();

			_title = Text(this, 26, X + 16, Y + 6, W - 32);
			_title.text = "Complexion";
			_status = Text(this, 15, X + 16, Y + 42, W - 32);
			_status.multiline = _status.wordWrap = true;
			_status.height = 40;

			_them = Button("Them", X + 16, Y + 86, 100, function ():void { Target("them"); });
			_me = Button("Me", X + 122, Y + 86, 100, function ():void { Target("me"); });
			_countText = Text(this, 15, X + 236, Y + 94, W - 252);

			for (var c:int = 0; c < CATS.length; c++) {
				var row:int = c < 5 ? 0 : 1;
				var col:int = c < 5 ? c : c - 5;
				_chips.push(Button(CAT_NAMES[c], X + 16 + col * 94, Y + 128 + row * 36, 88, Category(c), 14));
			}
			// The search: typed into, Enter searches.
			var box:Shape = new Shape();
			box.graphics.lineStyle(1, 0xFFFFFF, 0.6);
			box.graphics.beginFill(0xFFFFFF, 0.08);
			box.graphics.drawRect(X + 16 + 4 * 94 - 0, Y + 164, 88 + 0, 32);
			box.graphics.endFill();
			_search = new TextField();
			_search.defaultTextFormat = new TextFormat(GAME_FONT, 15, 0xFFFFFF);
			_search.embedFonts = true;
			_search.type = TextFieldType.INPUT;
			_search.selectable = true;
			_search.maxChars = 24;
			_search.x = X + 16 + 4 * 94 + 4;
			_search.y = Y + 170;
			_search.width = 80;
			_search.height = 24;
			// "Search" inside the box while it is empty: above it, it ran into the Scars button (0.1.17).
			_searchHint = Text(this, 15, X + 16 + 4 * 94 + 4, Y + 170, 80);
			_searchHint.text = "Search";
			_searchHint.alpha = 0.45;
			addChild(box);
			addChild(_search);
			_search.addEventListener(Event.CHANGE, function (e:Event):void { SearchHint(); });

			for (var i:int = 0; i < PER; i++) {
				var card:Sprite = new Sprite();
				card.x = X + 16 + (i % COLS) * (CARD_W + 2);
				card.y = GRID_Y + int(i / COLS) * (CARD_H + 6);
				card.buttonMode = true;
				card.mouseChildren = false;
				var pic:Sprite = new Sprite();
				pic.x = (CARD_W - CELL * PIC) / 2;
				pic.y = 3;
				var loader:Loader = new Loader();
				loader.scaleX = loader.scaleY = PIC;
				loader.contentLoaderInfo.addEventListener(IOErrorEvent.IO_ERROR, OnPictureError);
				pic.addChild(loader);
				var mask:Shape = new Shape();
				mask.graphics.beginFill(0xFFFFFF);
				mask.graphics.drawRect(0, 0, CELL * PIC, CELL * PIC);
				mask.graphics.endFill();
				pic.addChild(mask);
				pic.mask = mask;
				card.addChild(pic);
				var none:TextField = Text(card, 12, 4, 20, CARD_W - 8);  // an overlay with no picture: its kind
				none.multiline = none.wordWrap = true;
				none.height = 50;
				var label:TextField = Text(card, 11, 2, CELL * PIC + 6, CARD_W - 4);
				label.multiline = label.wordWrap = true;
				label.height = 30;
				var tick:TextField = Text(card, 16, CARD_W - 20, 2, 18);  // on them
				card.addEventListener(MouseEvent.CLICK, OnCardClick);
				_clickables.push({ s: card, f: CardAction(card) });
				card.addEventListener(MouseEvent.ROLL_OVER, OnCardOver);
				card.addEventListener(MouseEvent.ROLL_OUT, OnCardOut);
				addChild(card);
				_cards.push({ card: card, loader: loader, none: none, label: label, tick: tick, shown: "" });
			}
			var under:Number = GRID_Y + ROWS * (CARD_H + 6) + 4;
			Button("< Prev", X + 16, under, 90, function ():void { Turn(-1); }, 15);
			_pageText = Text(this, 15, X + 116, under + 6, 160);
			Button("Next >", X + W - 106, under, 90, function ():void { Turn(1); }, 15);
			var bottom:Number = under + 44;
			Button("Random", X + 16, bottom, 82, Roll, 15);
			Button("Clear", X + 102, bottom, 70, Clear, 15);
			Button("Whole body", X + 176, bottom, 96, Whole, 14);
			Button("Apply", X + W - 226, bottom, 100, Apply);
			Button("Cancel", X + W - 120, bottom, 104, Cancel);
			BuildKeyboard();

			addEventListener(MouseEvent.MOUSE_WHEEL, function (e:MouseEvent):void { Wheel(e.delta > 0 ? -1 : 1); });
			addEventListener(Event.ADDED_TO_STAGE, OnStage);
			addEventListener(Event.ENTER_FRAME, OnFrame);
			addEventListener(Event.ENTER_FRAME, OnWatch);
			Paint();
		}

		// ---- called by the root and by the bridge (UI.Invoke "root1.Menu_mc.<name>")

		public function Connect(a_f4se:Object):void {
			_f4se = a_f4se;
			Note(Fit());
			Ready();
		}

		// The layout is drawn for a 16:9 screen, the panel against its right edge. The game crops a 16:9 menu to fill
		// other screens, so on 16:10 the right card column, Scars, Search, Next and Cancel ran off the edge (player
		// report, 1920x1200, 12-28). The panel moves into the part of the stage the screen shows, and shrinks when that
		// part is shorter than the panel (ultrawide). Unknown (empty rectangle): the 16:9 place, as before.
		private function Fit():String {
			var r:Rectangle = null;
			try {
				r = Extensions.visibleRect;
			} catch (e:Error) {
				r = null;
			}
			if (r == null || r.width <= 0 || r.height <= 0) {
				x = y = 0;
				scaleX = scaleY = 1;
				return "screen: the visible area is unknown - the 16:9 layout";
			}
			var s:Number = Math.min(1, (r.width - 2 * EDGE) / W, (r.height - 2 * Y) / H);
			scaleX = scaleY = s;
			x = r.right - EDGE - (X + W) * s;
			y = r.top + Y - Y * s;
			return "screen: visible " + Math.round(r.left) + "," + Math.round(r.top) + " " + Math.round(r.width) + "x" +
				Math.round(r.height) + " of 1280x720, the panel at scale " + Math.round(s * 100) + "%";
		}

		// Whose skin: a name, whether an NPC was aimed at ("Them" works), "them" or "me", their sex and the build of
		// the picture atlases (an atlas drawn for another build is not mounted: no picture rather than the wrong one).
		public function SetTarget(a_name:String, a_canThem:Boolean, a_mode:String, a_female:Boolean, a_build:String):void {
			_title.text = a_name;
			_canThem = a_canThem;
			// Papyrus pools strings without case: "me" can arrive as "Me" (a second View press never went back, 0.1.16).
			_mode = String(a_mode).toLowerCase();
			_sex = a_female ? "Female" : "Male";
			_build = a_build;
			_mounted = {};
			_busy = false;
			alpha = 1.0;
			_page = 0;
			_focus = -1;
			Unload();
			Paint();
			Ask();
		}

		// The page asked for: "<total>|key<TAB>label<TAB>kind<TAB>on<TAB>atlas<TAB>cell|..." and the question's
		// number. An answer to a question no longer open is dropped. (The first window echoed the category and the
		// search back and compared them: Papyrus returned them in another case, every answer was dropped, and the
		// categories never changed the page -- the owner, 10-04.)
		public function SetPage(a_joined:String, a_ask:int):void {
			if (a_ask != _ask) {
				return;
			}
			var parts:Array = a_joined.split("|");
			_total = int(parts[0]);
			if (_total > 0 && _page >= Pages()) {
				_page = Pages() - 1;  // the list shrank under the page shown (Clear, a card taken off "On them")
				Ask();
				return;
			}
			_items = [];
			for (var i:int = 1; i < parts.length; i++) {
				var f:Array = String(parts[i]).split("\t");
				if (f.length >= 6) {
					_items.push({ key: f[0], label: f[1], kind: f[2], on: f[3] == "1", atlas: int(f[4]), cell: int(f[5]) });
				}
			}
			if (_focus >= _items.length) {
				_focus = _items.length - 1;
			}
			Redraw();
		}

		// A toggle's answer: whether a_key is on them now, and how many of Complexion's are.
		public function SetOn(a_key:String, a_on:Boolean, a_count:int):void {
			_count = a_count;
			for (var i:int = 0; i < _items.length; i++) {
				if (String(_items[i].key).toLowerCase() == a_key.toLowerCase()) {
					_items[i].on = a_on;
				}
			}
			Redraw();
			Ask();  // a page answered before the toggle may be on its way: this answer supersedes it
		}

		// The draft changed as a whole (Random, Clear): the page is asked for again.
		public function Refresh(a_count:int):void {
			_count = a_count;
			Ask();
		}

		// A new opening. F4SE keeps the movie between openings and unmounts the pictures when it closes, so each
		// opening starts from nothing and asks the bridge for its contents again (Silhouette's lesson).
		public function Begin():void {
			_closing = false;
			_busy = false;
			alpha = 1.0;
			_items = [];
			_total = 0;
			_count = 0;
			_page = 0;
			_focus = -1;
			_mounted = {};
			_ask++;
			_mode = "";
			_canThem = false;
			_sex = "";
			_build = "";
			_search.text = "";
			SearchHint();
			_kbOpen = false;
			if (_kb) {
				_kb.visible = false;
			}
			Unload();
			_title.text = "Complexion";
			_status.text = "";
			_ready = true;
			_readyAt = getTimer();
			Paint();
			Send("Complexion_WindowReady");
		}

		public function SetStatus(a_status:String):void {
			_status.text = a_status;
		}

		// The game's menu controls: the gamepad's (and keyboard's) Accept, Cancel and directions; bumpers turn pages,
		// triggers change the category. They only ADD to the mouse and the raw keys.
		public function ProcessUserEvent(a_control:String, a_pressed:Boolean):Boolean {
			// With the free camera on, the game turns the left mouse button into "WorldZUp" and never delivers the
			// click (Silhouette, measured): the panel clicks whatever is under the cursor itself.
			if (a_control == "WorldZUp") {
				if (a_pressed) {
					ClickAtCursor();
				}
				return true;
			}
			if (a_control == "WorldZDown") {
				return true;
			}
			// And the wheel arrives as "CameraZUp" / "CameraZDown", one per frame while it rolls (measured 10-04:
			// a dozen for one flick), never as a MOUSE_WHEEL: a flick turns one page.
			if (a_control == "CameraZUp" || a_control == "CameraZDown") {
				if (a_pressed) {
					Wheel(a_control == "CameraZUp" ? -1 : 1);
				}
				return true;
			}
			// Typing in the search: its keys are the search's (Esc and Enter leave it -- not Cancel, not Accept).
			if (stage && (stage.focus == _search || getTimer() - _searchLeftAt < 300)) {
				return a_control != "LShoulder" && a_control != "RShoulder" && a_control != "LTrigger" && a_control != "RTrigger"
					? true : ProcessPad(a_control, a_pressed);
			}
			return _padSeen ? false : ProcessPad(a_control, a_pressed);
		}

		// The gamepad, from the DLL (src/Pad.cpp, 0.1.15): the window has no menu input context, so the game never
		// hands it the pad's menu controls. One call per press; the left stick arrives as Up / Down / Left / Right.
		public function PadEvent(a_control:String):void {
			_padSeen = true;
			if (stage && stage.focus == _search) {
				stage.focus = null;
				_searchLeftAt = getTimer();
				SearchHint();
			}
			ProcessPad(a_control, true);
		}

		private function ProcessPad(a_control:String, a_pressed:Boolean):Boolean {
			var early:Boolean = !_ready || getTimer() - _readyAt < 400;
			if (early && (a_control == "Cancel" || a_control == "Accept")) {
				return true;  // the key that opened the window, not an answer
			}
			if (_kbOpen) {
				if (a_pressed) {
					KeyboardPad(a_control);
				}
				return true;
			}
			var ours:Boolean = true;
			switch (a_control) {
				case "Cancel":    if (a_pressed) { Cancel(); } break;
				case "Accept":    if (a_pressed) { ToggleFocus(); } break;
				case "XButton":   if (a_pressed) { Apply(); } break;
				case "YButton":   if (a_pressed) { Roll(); } break;
				case "Up":        if (a_pressed) { if (AtTop()) { KeyboardShow(true); } else { Move(-COLS); } } break;
				case "Down":      if (a_pressed) { Move(COLS); } break;
				case "Left":      if (a_pressed) { Move(-1); } break;
				case "Right":     if (a_pressed) { Move(1); } break;
				case "LShoulder": if (a_pressed) { Turn(-1); } break;
				case "RShoulder": if (a_pressed) { Turn(1); } break;
				case "LTrigger":  if (a_pressed) { NextCategory(-1); } break;
				case "RTrigger":  if (a_pressed) { NextCategory(1); } break;
				case "LThumb":    if (a_pressed) { Clear(); } break;
				case "RThumb":    if (a_pressed) { Whole(); } break;
				case "Back":      if (a_pressed) { Target(_mode == "me" ? "them" : "me"); } break;
				default:          ours = false;
			}
			return ours;
		}

		// ---- inside

		private function OnStage(e:Event):void {
			stage.addEventListener(KeyboardEvent.KEY_DOWN, OnKey);
			stage.addEventListener(Event.RESIZE, function (e:Event):void { Fit(); });
			Fit();
		}

		private function OnWatch(e:Event):void {
			if (_closing && getTimer() - _closingAt > 1500) {
				_closing = false;
				Note("the close asked for did not come: the window takes clicks again");
			}
		}

		// A click acts once: with the free camera on it can come as WorldZUp AND as a CLICK, in either order (the
		// first window's mouse-down guard trusted an order; microscope, 10-04).
		private function Once():Boolean {
			var now:int = getTimer();
			if (now - _actAt < 250) {
				return false;
			}
			_actAt = now;
			return true;
		}

		private function ClickAtCursor():void {
			if (!stage) {
				return;
			}
			var x:Number = stage.mouseX;
			var y:Number = stage.mouseY;
			if (_search.hitTestPoint(x, y, true)) {
				stage.focus = _search;
				SearchHint();
				return;
			}
			for (var i:int = 0; i < _clickables.length; i++) {
				var c:Object = _clickables[i];
				if (c.s.visible && c.s.alpha > 0.45 && c.s.hitTestPoint(x, y, true)) {
					if (Once()) {
						c.f();
					}
					return;
				}
			}
		}

		private function CardAction(a_card:Sprite):Function {
			return function ():void {
				var i:int = CardIndex(a_card);
				if (i >= 0) {
					_focus = i;
					Toggle(i);
				}
			};
		}

		private var _pictureErrors:int = 0;

		// Every card's picture forgotten: the next Redraw loads it again. F4SE unmounts the images when the window
		// closes, and a card that kept its loaded atlas showed nothing at the next opening (microscope, 10-04).
		private function Unload():void {
			for (var i:int = 0; i < _cards.length; i++) {
				_cards[i].shown = "";
				_cards[i].loader.name = "";
				_cards[i].loader.unload();
			}
		}

		private function OnPictureError(e:IOErrorEvent):void {
			if (_pictureErrors++ < 3) {
				Note("a picture did not load: " + e.text);
			}
			var info:LoaderInfo = e.target as LoaderInfo;
			if (info && info.loader) {
				info.loader.name = "";  // tried again when the card next changes
			}
		}

		private function Note(a_line:String):void {
			Send("Complexion_WindowNote", a_line);
		}

		private function OnFrame(e:Event):void {
			if (_ready) {
				removeEventListener(Event.ENTER_FRAME, OnFrame);
				return;
			}
			if (!_f4se && root && root["f4se"]) {
				_f4se = root["f4se"];
			}
			if (_f4se) {
				Ready();
			}
		}

		private function Ready():void {
			if (!_ready) {
				_ready = true;
				_readyAt = getTimer();
				Send("Complexion_WindowReady");
			}
		}

		// The img:// of atlas a_n of the target's sex, mounted the first time a card needs it; "" when it cannot
		// be. The path is relative to Data/Textures, as F4SE's own mods pass it; the Textures-rooted spelling too.
		private function Atlas(a_n:int):String {
			if (a_n < 0 || _sex == "" || _build == "") {
				return "";
			}
			var key:String = String(a_n);
			if (_mounted[key] != undefined) {
				return _mounted[key];
			}
			var name:String = "ComplexionThumbs" + _sex + _build + "_" + a_n;
			var file:String = "Complexion/Thumbs" + _sex + "_" + _build + "_" + a_n + ".dds";
			var got:String = "";
			if (_f4se && _f4se.MountImage != null) {
				if (_f4se.MountImage(MENU, file, name) || _f4se.MountImage(MENU, "Textures/" + file, name)) {
					got = "img://" + name;
				}
			}
			Note("atlas " + file + (got == "" ? " could not be mounted" : " mounted"));
			_mounted[key] = got;
			return got;
		}

		// Raw keys: Esc and Tab cancel, Enter applies (or searches, typing in the search), Space toggles the card
		// in focus, the arrows move it, Page Up / Down turn pages.
		private function OnKey(e:KeyboardEvent):void {
			if (stage && stage.focus == _search) {
				if (e.keyCode == 13) {
					stage.focus = null;
					_searchLeftAt = getTimer();
					_page = 0;
					_focus = -1;
					Ask();
				} else if (e.keyCode == 27) {
					stage.focus = null;
					_searchLeftAt = getTimer();
				}
				SearchHint();
				return;
			}
			switch (e.keyCode) {
				case 27:
				case 9:
					Cancel();
					break;
				case 13:
					Apply();
					break;
				case 32:
					ToggleFocus();
					break;
				case 37:
					Move(-1);
					break;
				case 39:
					Move(1);
					break;
				case 38:
					Move(-COLS);
					break;
				case 40:
					Move(COLS);
					break;
				case 33:
					Turn(-1);
					break;
				case 34:
					Turn(1);
					break;
			}
		}

		private function Apply():void {
			if (!_closing) {
				_closing = true;
				_closingAt = getTimer();
				Send("Complexion_WindowApply");
			}
		}

		private function Cancel():void {
			if (!_closing) {
				_closing = true;
				_closingAt = getTimer();
				Send("Complexion_WindowCancel");
			}
		}

		private function Roll():void {
			if (!_busy && !_closing) {
				Send("Complexion_WindowRoll");
			}
		}

		// The camera back to the whole of them (a pick moves it close to where the mark sits).
		private function Whole():void {
			if (!_busy && !_closing) {
				Send("Complexion_WindowWhole");
			}
		}

		// A wheel notch: a run of them close together turns one page, a long roll one more every 0.4 s.
		private function Wheel(a_by:int):void {
			var now:int = getTimer();
			var fresh:Boolean = now - _wheelAt > 150;
			_wheelAt = now;
			if (fresh || now - _wheelTurnAt > 400) {
				_wheelTurnAt = now;
				Turn(a_by);
			}
		}

		private function Clear():void {
			if (!_busy && !_closing) {
				Send("Complexion_WindowClear");
			}
		}

		private function Target(a_mode:String):void {
			if (_busy || _closing || a_mode == _mode || (a_mode == "them" && !_canThem)) {
				return;
			}
			_busy = true;
			_ask++;
			alpha = 0.6;
			Send("Complexion_WindowTarget", a_mode);
		}

		private function Category(a_index:int):Function {
			return function ():void {
				_cat = a_index;
				_page = 0;
				_focus = -1;
				Paint();
				Ask();
			};
		}

		private function NextCategory(a_by:int):void {
			_cat = (_cat + a_by + CATS.length) % CATS.length;
			_page = 0;
			_focus = -1;
			Paint();
			Ask();
		}

		private function Pages():int {
			return Math.max(1, Math.ceil(_total / PER));
		}

		private function Turn(a_by:int):void {
			var p:int = Math.max(0, Math.min(_page + a_by, Pages() - 1));
			if (p != _page) {
				_page = p;
				_focus = -1;
				Ask();
			}
		}

		// The page shown, asked for: the category, the search, the page.
		private function Ask():void {
			if (_mode == "" || _busy) {
				return;
			}
			_ask++;
			Send("Complexion_WindowPage", CATS[_cat], _search.text, _page, _ask);
		}

		private function Move(a_by:int):void {
			if (_items.length == 0) {
				return;
			}
			if (_focus < 0) {
				_focus = 0;
			} else {
				var at:int = _focus + a_by;
				if (at < 0 && _page > 0) {
					Turn(-1);
					return;
				}
				if (at >= _items.length && _page < Pages() - 1) {
					Turn(1);
					return;
				}
				_focus = Math.max(0, Math.min(at, _items.length - 1));
			}
			Redraw();
		}

		private function ToggleFocus():void {
			if (_focus >= 0 && _focus < _items.length) {
				Toggle(_focus);
			}
		}

		private function Toggle(a_i:int):void {
			if (_busy || _closing) {
				return;
			}
			Send("Complexion_WindowToggle", _items[a_i].key);
		}

		private function Paint():void {
			for (var c:int = 0; c < _chips.length; c++) {
				Mark(_chips[c], c == _cat, true);
			}
			Mark(_them, _mode == "them", _canThem);
			Mark(_me, _mode == "me", true);
			Redraw();
		}

		private function Redraw():void {
			for (var i:int = 0; i < _cards.length; i++) {
				var c:Object = _cards[i];
				var it:Object = i < _items.length ? _items[i] : null;
				c.card.visible = it != null;
				if (!it) {
					continue;
				}
				c.label.text = it.label;
				c.tick.text = it.on ? "+" : "";
				var url:String = it.cell >= 0 ? Atlas(it.atlas) : "";
				c.none.text = url == "" ? String(it.kind).replace("_", " ") : "";
				var shown:String = url == "" ? "" : url + "#" + it.cell;
				if (shown != c.shown) {
					c.shown = shown;
					c.loader.visible = url != "";
					if (url != "") {
						c.loader.x = -(it.cell % ATLAS_COLS) * CELL * PIC;
						c.loader.y = -int(it.cell / ATLAS_COLS) * CELL * PIC;
						if (c.loader.name != url) {
							c.loader.name = url;
							c.loader.load(new URLRequest(url));
						}
					}
				}
				Frame(c.card, it.on ? 2 : (i == _focus ? 1 : 0));
			}
			_countText.text = _count + " of Complexion's on them";
			_pageText.text = _total > 0 ? "page " + (_page + 1) + " of " + Pages() + " (" + _total + ")" : "nothing here";
		}

		private function CardIndex(a_card:Object):int {
			for (var i:int = 0; i < _cards.length; i++) {
				if (_cards[i].card == a_card) {
					return i < _items.length ? i : -1;
				}
			}
			return -1;
		}

		private function OnCardClick(e:MouseEvent):void {
			var i:int = CardIndex(e.currentTarget);
			if (i >= 0 && Once()) {
				_focus = i;
				Toggle(i);
			}
		}

		private function OnCardOver(e:MouseEvent):void {
			var i:int = CardIndex(e.currentTarget);
			if (i >= 0 && !_items[i].on) {
				Frame(Sprite(e.currentTarget), 1);
			}
		}

		private function OnCardOut(e:MouseEvent):void {
			Redraw();
		}

		// A card's frame: 0 none, 1 under the pointer or in focus, 2 on them.
		private function Frame(a_card:Sprite, a_level:int):void {
			a_card.graphics.clear();
			a_card.graphics.lineStyle(a_level == 2 ? 2 : 1, a_level == 2 ? 0x9CFF9C : 0xFFFFFF, a_level == 0 ? 0.15 : a_level == 1 ? 0.6 : 1.0);
			a_card.graphics.beginFill(a_level == 2 ? 0x9CFF9C : 0xFFFFFF, a_level == 2 ? 0.16 : 0.03);
			a_card.graphics.drawRect(0, 0, CARD_W, CARD_H);
			a_card.graphics.endFill();
		}

		private function Send(a_event:String, ... a_args):void {
			if (_f4se && _f4se.SendExternalEvent != null) {
				_f4se.SendExternalEvent.apply(_f4se, [a_event].concat(a_args));
			}
		}

		// ---- the pad's search keyboard (0.1.16, Wiki Framework 1.0.1's pattern)

		// Up from the top row of the first page, or with nothing listed, goes to the search.
		private function AtTop():Boolean {
			return _items.length == 0 || (_page == 0 && _focus >= 0 && _focus < COLS);
		}

		private function BuildKeyboard():void {
			_kb = new Sprite();
			var back:Shape = new Shape();
			back.graphics.lineStyle(1, 0xFFFFFF, 0.8);
			back.graphics.beginFill(0x000000, 0.96);
			back.graphics.drawRect(-8, -8, 10 * KB_KEY + 14, 5 * KB_KEY + 40);
			back.graphics.endFill();
			_kb.addChild(back);
			_kbCursor = new Shape();
			_kbCursor.graphics.beginFill(0xFFFFFF, 0.35);
			_kbCursor.graphics.drawRect(0, 0, KB_KEY - 2, KB_KEY - 2);
			_kbCursor.graphics.endFill();
			_kb.addChild(_kbCursor);
			for (var r:int = 0; r < KB_ROWS.length; r++) {
				for (var c:int = 0; c < 10; c++) {
					KeyCell(r, c, c, String(KB_ROWS[r]).charAt(c).toUpperCase());
				}
			}
			KeyCell(4, 0, 3, "SPACE");
			KeyCell(4, 4, 6, "DEL");
			KeyCell(4, 7, 9, "DONE");
			var hint:TextField = Text(_kb, 12, 0, 5 * KB_KEY + 6, 10 * KB_KEY);
			hint.text = "A  Type     X  Delete     Y  Space     B  Done";
			_kb.x = X + (W - 10 * KB_KEY) / 2;
			_kb.y = GRID_Y + 12;
			_kb.visible = false;
			_kb.mouseEnabled = false;
			_kb.mouseChildren = false;
			addChild(_kb);
		}

		private function KeyCell(a_row:int, a_c0:int, a_c1:int, a_label:String):void {
			var cell:Shape = new Shape();
			var w:Number = (a_c1 - a_c0 + 1) * KB_KEY - 2;
			cell.graphics.lineStyle(1, 0xFFFFFF, 0.6);
			cell.graphics.beginFill(0xFFFFFF, 0.06);
			cell.graphics.drawRect(0, 0, w, KB_KEY - 2);
			cell.graphics.endFill();
			cell.x = a_c0 * KB_KEY;
			cell.y = a_row * KB_KEY;
			_kb.addChild(cell);
			var t:TextField = Text(_kb, 14, cell.x, cell.y + 5, w);
			var f:TextFormat = t.defaultTextFormat;
			f.align = "center";
			t.defaultTextFormat = f;
			t.text = a_label;
		}

		// The last row's three wide keys: the first and last column of the one under a_col.
		private static function Span(a_col:int):Array {
			return a_col <= 3 ? [0, 3] : (a_col <= 6 ? [4, 6] : [7, 9]);
		}

		private function KeyboardShow(a_show:Boolean):void {
			if (!_kb || _closing) {
				return;
			}
			_kbOpen = a_show;
			_kb.visible = a_show;
			if (stage && stage.focus == _search) {
				stage.focus = null;
			}
			if (a_show) {
				_kbRow = 0;
				_kbCol = 0;
				KeyboardCursor();
			}
		}

		private function KeyboardCursor():void {
			var c0:int = _kbCol;
			var c1:int = _kbCol;
			if (_kbRow == 4) {
				var span:Array = Span(_kbCol);
				c0 = span[0];
				c1 = span[1];
			}
			_kbCursor.x = c0 * KB_KEY;
			_kbCursor.y = _kbRow * KB_KEY;
			_kbCursor.width = (c1 - c0 + 1) * KB_KEY - 2;
		}

		private function KeyboardPad(a_control:String):void {
			switch (a_control) {
				case "Up":      _kbRow = (_kbRow + 4) % 5; break;
				case "Down":    _kbRow = (_kbRow + 1) % 5; break;
				case "Left":    _kbCol = _kbRow == 4 ? (Span(_kbCol)[0] + 9) % 10 : (_kbCol + 9) % 10; break;
				case "Right":   _kbCol = _kbRow == 4 ? (Span(_kbCol)[1] + 1) % 10 : (_kbCol + 1) % 10; break;
				case "Accept":  KeyboardType(); return;
				case "XButton": KeyboardEdit("del"); return;
				case "YButton": KeyboardEdit(" "); return;
				case "Cancel":  KeyboardShow(false); return;
				default:        return;
			}
			if (_kbRow == 4) {
				_kbCol = Span(_kbCol)[0];
			}
			KeyboardCursor();
		}

		private function KeyboardType():void {
			if (_kbRow < 4) {
				KeyboardEdit(String(KB_ROWS[_kbRow]).charAt(_kbCol));
			} else if (_kbCol <= 3) {
				KeyboardEdit(" ");
			} else if (_kbCol <= 6) {
				KeyboardEdit("del");
			} else {
				KeyboardShow(false);
			}
			KeyboardCursor();
		}

		// Every letter searches at once, as Enter does in the search box.
		private function KeyboardEdit(a_what:String):void {
			var t:String = _search.text;
			if (a_what == "del") {
				t = t.substr(0, Math.max(0, t.length - 1));
			} else if (t.length < _search.maxChars) {
				t += a_what;
			}
			if (t != _search.text) {
				_search.text = t;
				SearchHint();
				_page = 0;
				_focus = -1;
				Ask();
			}
		}

		private function SearchHint():void {
			if (_searchHint) {
				_searchHint.visible = _search.text.length == 0 && !(stage && stage.focus == _search);
			}
		}

		private function Text(a_parent:Sprite, a_size:int, a_x:Number, a_y:Number, a_w:Number):TextField {
			var t:TextField = new TextField();
			t.defaultTextFormat = new TextFormat(GAME_FONT, a_size, 0xFFFFFF);
			t.embedFonts = true;
			t.selectable = false;
			t.mouseEnabled = false;
			t.x = a_x;
			t.y = a_y;
			t.width = a_w;
			t.height = a_size + 10;
			a_parent.addChild(t);
			return t;
		}

		private function Button(a_label:String, a_x:Number, a_y:Number, a_w:Number, a_click:Function, a_size:int = 18):Sprite {
			var b:Sprite = new Sprite();
			b.x = a_x;
			b.y = a_y;
			b.buttonMode = true;
			b.mouseChildren = false;
			b.name = String(a_w);
			var t:TextField = new TextField();
			t.defaultTextFormat = new TextFormat(GAME_FONT, a_size, 0xFFFFFF);
			t.embedFonts = true;
			t.selectable = false;
			t.autoSize = TextFieldAutoSize.LEFT;
			t.text = a_label;
			t.x = Math.max(4, (a_w - t.width) / 2);
			t.y = a_size > 16 ? 5 : 6;
			b.addChild(t);
			b.addEventListener(MouseEvent.CLICK, function (e:MouseEvent):void {
				if (Once()) {
					a_click();
				}
			});
			_clickables.push({ s: b, f: a_click });
			addChild(b);
			Mark(b, false, true);
			return b;
		}

		private function Mark(a_button:Sprite, a_on:Boolean, a_enabled:Boolean):void {
			var w:Number = Number(a_button.name);
			a_button.graphics.clear();
			a_button.graphics.lineStyle(1, 0xFFFFFF, a_enabled ? 0.8 : 0.25);
			a_button.graphics.beginFill(0xFFFFFF, a_on ? 0.3 : 0.06);
			a_button.graphics.drawRect(0, 0, w, 32);
			a_button.graphics.endFill();
			a_button.alpha = a_enabled ? 1.0 : 0.4;
		}
	}
}
