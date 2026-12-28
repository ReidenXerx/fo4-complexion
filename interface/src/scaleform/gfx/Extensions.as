package scaleform.gfx {
	import flash.geom.Rectangle;

	// Compile-time stand-in for Scaleform's own scaleform.gfx.Extensions (Fallout4.exe carries the native class:
	// "visibleRect", "isScaleform" next to "Extensions"). In the game the native class is found first; outside it
	// this one answers, with an empty rectangle the panel reads as "unknown, keep the 16:9 layout".
	public final class Extensions {
		public static function get isScaleform():Boolean {
			return false;
		}

		public static function get visibleRect():Rectangle {
			return new Rectangle(0, 0, 0, 0);
		}
	}
}
