package com.example.ui.theme

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

@Immutable
data class CinemaDesignTokens(
    val isTvLayout: Boolean = false,
    val reduceMotion: Boolean = false,
    val screenHorizontalPadding: Dp = 20.dp,
    val cardSpacing: Dp = 14.dp,
    val glassBackground: Color = GlassSurface,
    val glassBorder: Color = HairlineGlassBorder,
    val ratingGold: Color = AppleAmberGold,
    val freshGreen: Color = EmeraldFresh,
    val telemetrySky: Color = SkyTelemetry,
    val focusRing: Color = TvFocusRing
)

val LocalCinemaTokens = staticCompositionLocalOf { CinemaDesignTokens() }

private val CinemaDarkColorScheme = darkColorScheme(
    primary = CinemaCrimson,
    onPrimary = ObsidianVoid,
    primaryContainer = CinemaCrimsonSoft,
    onPrimaryContainer = SilkWhite,
    secondary = CoolSilver,
    onSecondary = ObsidianVoid,
    secondaryContainer = ElevatedSlate,
    onSecondaryContainer = SilkWhite,
    tertiary = AppleAmberGold,
    onTertiary = ObsidianVoid,
    background = ObsidianVoid,
    onBackground = SilkWhite,
    surface = VelvetCharcoal,
    onSurface = SilkWhite,
    surfaceVariant = ElevatedSlate,
    onSurfaceVariant = CoolSilver,
    outline = HairlineGlassBorder,
    outlineVariant = MutedPewter,
    error = ErrorCoral,
    onError = ObsidianVoid
)

private val CinemaShapes = Shapes(
    extraSmall = RoundedCornerShape(8.dp),
    small = RoundedCornerShape(12.dp),
    medium = RoundedCornerShape(18.dp),
    large = RoundedCornerShape(24.dp),
    extraLarge = RoundedCornerShape(32.dp)
)

@Composable
fun LampaCinemaTheme(
    isTvLayout: Boolean = false,
    reduceMotion: Boolean = false,
    content: @Composable () -> Unit
) {
    val tokens = CinemaDesignTokens(
        isTvLayout = isTvLayout,
        reduceMotion = reduceMotion,
        screenHorizontalPadding = if (isTvLayout) 40.dp else 18.dp,
        cardSpacing = if (isTvLayout) 18.dp else 12.dp
    )

    CompositionLocalProvider(LocalCinemaTokens provides tokens) {
        MaterialTheme(
            colorScheme = CinemaDarkColorScheme,
            typography = CinemaTypography,
            shapes = CinemaShapes,
            content = content
        )
    }
}
