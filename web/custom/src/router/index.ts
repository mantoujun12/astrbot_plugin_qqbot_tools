import { createRouter, createWebHashHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  { path: '/', redirect: { name: 'status' } },
  {
    path: '/status',
    name: 'status',
    component: () => import('../views/StatusOverviewView.vue'),
  },
  {
    path: '/robots',
    name: 'robots',
    component: () => import('../views/RobotsView.vue'),
  },
  {
    path: '/panel',
    name: 'panel',
    component: () => import('../views/PanelView.vue'),
  },
  {
    path: '/menu',
    name: 'menu',
    component: () => import('../views/MenuView.vue'),
  },
  {
    path: '/logs',
    name: 'logs',
    component: () => import('../views/LogsView.vue'),
  },
  {
    path: '/settings',
    name: 'settings',
    component: () => import('../views/SettingsView.vue'),
  },
  { path: '/:pathMatch(.*)*', redirect: { name: 'status' } },
]

/**
 * Hash routing is mandatory: AstrBot serves view assets by real file path
 * under a token prefix, so history routing would 404 on refresh; the official
 * docs also recommend hash routing for plugin view SPAs.
 */
export const router = createRouter({
  history: createWebHashHistory(),
  routes,
})
