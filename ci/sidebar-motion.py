from pathlib import Path
import sys
root=Path(sys.argv[1])
if True:
 p=root/'app/src/main/java/com/nuvio/tv/MainActivity.kt'; s=p.read_text(); old='animationSpec = tween(if (isSidebarExpanded) 360 else 280, easing = FastOutSlowInEasing),'; assert s.count(old)==1
 s=s.replace(old,'animationSpec = androidx.compose.animation.core.spring(dampingRatio = 1f, stiffness = 420f, visibilityThreshold = 0.001f),'); p.write_text(s)
