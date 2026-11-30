/**
 * Mock data for local development (`pnpm dev` has no AstrBot bridge).
 *
 * Mock mode is read-only: save/sync entry points throw, and pages show the
 * common.mockBanner notice so fake data is never mistaken for real state.
 */

import { PLUGIN_VERSION } from '../version'
import type { PluginConfig, RobotsConfig, StatusResponse } from './types'

export function mockPluginConfig(): PluginConfig {
  return {
    language: 'zh-CN',
    primary_color: '#3c96ca',
    secondary_color: '#2f86bd',
  }
}

export function mockRobotsConfig(): RobotsConfig {
  return {
    version: 1,
    available_scenes: ['c2c', 'group', 'channel', 'dm'],
    panel_limits: { name_max: 14, desc_max: 30, items_max: 20 },
    menu_limits: { top_level_max: 10, sub_items_max: 5, name_max: 10, sub_name_max: 14 },
    robots: [
      {
        id: 'demo-robot-1',
        name: '演示机器人',
        appid: '102000001',
        platform: 'qq_official',
        secret_masked: '**',
        secret_set: true,
        panel: {
          scenes: {
            c2c: {
              enabled: true,
              items: [
                { name: '/help', desc: '查看帮助' },
                { name: '/status', desc: '查看状态' },
              ],
            },
            group: { enabled: false, items: [] },
            channel: { enabled: false, items: [] },
            dm: { enabled: false, items: [] },
          },
        },
        menu: {
          enabled: true,
          items: [
            { type: 'send_message', name: '帮助', message: '/help', parent: '' },
            { type: 'link', name: '官网', link: 'https://example.com', parent: '' },
            { type: 'menu', name: '更多' },
            { type: 'send_message', name: '设置', message: '/settings', parent: '更多' },
          ],
        },
      },
    ],
  }
}

export function mockStatus(): StatusResponse {
  return {
    plugin: { name: 'astrbot_plugin_qqbot_tools', version: PLUGIN_VERSION },
    language: 'zh-CN',
    sync: { running: false },
    counts: {
      robots: 1,
      panel_items: 2,
      panel_scenes: 1,
      menu_items: 4,
      menu_enabled: 1,
    },
    robots: [
      {
        id: 'demo-robot-1',
        name: '演示机器人',
        appid: '102****01',
        platform: 'qq_official',
        panel: {
          scenes: {
            c2c: { enabled: true, items: 2, panel_id: 'p_demo', synced: true },
            group: { enabled: false, items: 0, panel_id: '', synced: false },
            channel: { enabled: false, items: 0, panel_id: '', synced: false },
            dm: { enabled: false, items: 0, panel_id: '', synced: false },
          },
        },
        menu: { enabled: true, top_level: 3, sub_items: 1, total: 4, synced: true },
      },
    ],
  }
}
