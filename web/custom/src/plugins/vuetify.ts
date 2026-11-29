import { createVuetify } from 'vuetify'
import { aliases, mdi } from 'vuetify/iconsets/mdi-svg'
import { THEME_DARK, THEME_LIGHT, darkTheme, lightTheme } from '../theme'

/**
 * Vuetify instance.
 *
 * - Icons use the MDI SVG icon set: imported by name from @mdi/js so only the
 *   icons actually used are bundled, no icon font.
 * - Styles are NOT imported here; scss/style.scss compiles Vuetify's sass
 *   build with the ported AstrBot Dashboard settings (see scss/settings.scss).
 * - Themes use the host-aligned palettes from ../theme.
 */
export const vuetify = createVuetify({
  display: {
    // Restore the v3 thresholds: Vuetify 4's defaults are smaller overall,
    // while the host dashboard runs Vuetify 3.
    thresholds: { xs: 0, sm: 600, md: 960, lg: 1280, xl: 1920, xxl: 2560 },
    // Temporary-drawer breakpoint, matching the host page layer's 959.98px.
    mobileBreakpoint: 'md',
  },
  defaults: {
    // Tighter grid gutters: Vuetify defaults to 24px, the host page layer
    // uses a 16px gap. Set in defaults so every v-row picks it up.
    VRow: { density: 'comfortable' },
    // Component defaults aligned with the host dashboard's plugins/vuetify.ts,
    // plus form controls and the host's switch usage (inset + compact).
    VCard: { rounded: 'card' },
    VTextField: { rounded: 'control', variant: 'outlined', density: 'comfortable' },
    VSelect: { rounded: 'control', variant: 'outlined', density: 'comfortable' },
    VTextarea: { rounded: 'control', variant: 'outlined', density: 'comfortable' },
    VBtnToggle: { rounded: 'control' },
    VBtnGroup: { rounded: 'control' },
    VSnackbar: { rounded: 'lg', elevation: 6 },
    VTooltip: { location: 'top' },
    VSwitch: { color: 'primary', density: 'compact', inset: true, hideDetails: true },
    VCheckbox: { color: 'primary', density: 'compact', hideDetails: true },
  },
  theme: {
    defaultTheme: THEME_LIGHT,
    themes: {
      [THEME_LIGHT]: lightTheme,
      [THEME_DARK]: darkTheme,
    },
  },
  icons: {
    defaultSet: 'mdi',
    aliases,
    sets: { mdi },
  },
})
