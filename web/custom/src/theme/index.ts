/**
 * Theme palettes aligned with the AstrBot host dashboard's LightTheme /
 * DarkTheme. The plugin view runs in a sandboxed iframe and does not inherit
 * the host's --v-theme-* variables, so it registers its own copy.
 *
 * Color keys mirror the host palette (borderLight, containerBg, secondaryText
 * and the light* variants) because the ported scss set references them.
 */

import type { ThemeDefinition, useTheme } from 'vuetify'

/** Theme names also become DOM classes: v-theme--<name> */
export const THEME_LIGHT = 'qqbotTools'
export const THEME_DARK = 'qqbotToolsDark'

export interface ThemeColors {
  primary: string
  secondary: string
}

export const DEFAULT_THEME_COLORS: ThemeColors = {
  primary: '#3c96ca',
  secondary: '#2f86bd',
}

const HEX_COLOR_RE = /^#[0-9a-fA-F]{6}$/

export const lightTheme: ThemeDefinition = {
  dark: false,
  variables: {
    'border-color': '#1e88e5',
  },
  colors: {
    primary: '#3c96ca',
    secondary: '#2f86bd',
    info: '#03c9d7',
    success: '#00c853',
    warning: '#ffc107',
    error: '#f44336',
    accent: '#FFAB91',
    lightprimary: '#eef2f6',
    lightsecondary: '#e8f3fa',
    lightsuccess: '#b9f6ca',
    lighterror: '#f9d8d8',
    lightwarning: '#fff8e1',
    primaryText: '#1b1c1d',
    secondaryText: '#000000aa',
    darkprimary: '#1565c0',
    darksecondary: '#236b99',
    borderLight: '#d0d0d0',
    border: '#d0d0d0',
    inputBorder: '#787878',
    containerBg: '#fffffff4',
    surface: '#fff',
    'on-surface-variant': '#fff',
    gray100: '#fafafacc',
    primary200: '#90caf9',
    secondary200: '#8cc4e1',
    background: '#ffffff',
    overlay: '#ffffffaa',
    codeBg: '#ececec',
    preBg: 'rgb(249, 249, 249)',
  },
}

export const darkTheme: ThemeDefinition = {
  dark: true,
  variables: {
    'border-color': '#3c96ca',
  },
  colors: {
    primary: '#5ba4d4',
    secondary: '#4a95c4',
    info: '#03c9d7',
    success: '#52c41a',
    warning: '#faad14',
    error: '#ff4d4f',
    accent: '#FFAB91',
    lightprimary: '#1a2e3d',
    lightsecondary: '#1a2e3d',
    lightsuccess: '#1a3a1a',
    lighterror: '#3d1a1a',
    lightwarning: '#3d351a',
    primaryText: '#e8eaed',
    secondaryText: '#ffffffdd',
    darkprimary: '#3a8ab8',
    darksecondary: '#3a8ab8',
    borderLight: '#3a3a3a',
    border: '#333333ee',
    inputBorder: '#787878',
    containerBg: '#1a1a1a',
    surface: '#242424',
    'on-surface-variant': '#e0e0e0',
    gray100: '#cccccccc',
    primary200: '#84c9ea',
    secondary200: '#8cc4e1',
    background: '#1a1a1a',
    overlay: '#111111aa',
    codeBg: '#282833',
    preBg: 'rgb(23, 23, 23)',
  },
}

export function isHexColor(value: unknown): value is string {
  return typeof value === 'string' && HEX_COLOR_RE.test(value)
}

export function resolveThemeColors(
  config:
    | {
        primary_color?: unknown
        secondary_color?: unknown
      }
    | null
    | undefined,
): ThemeColors {
  return {
    primary: isHexColor(config?.primary_color)
      ? config.primary_color.trim().toLowerCase()
      : DEFAULT_THEME_COLORS.primary,
    secondary: isHexColor(config?.secondary_color)
      ? config.secondary_color.trim().toLowerCase()
      : DEFAULT_THEME_COLORS.secondary,
  }
}

/** Apply persisted colors to both registered themes. */
export function applyThemeColors(
  theme: ReturnType<typeof useTheme>,
  colors: ThemeColors,
): void {
  for (const name of [THEME_LIGHT, THEME_DARK]) {
    const definition = theme.themes.value[name]
    if (!definition) continue
    definition.colors.primary = colors.primary
    definition.colors.secondary = colors.secondary
  }
}
