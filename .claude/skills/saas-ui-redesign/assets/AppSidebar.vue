<!--
  AppSidebar: collapsible left sidebar with off-canvas drawer under 768px and an
  automatic icons-only rail on tablets.
  TEMPLATE: copy into src/components/, replace `navItems`, keep the rest.
  Requires the CSS custom properties from tokens.css (--sidebar-*, --space-*, ...).

  BREAKPOINTS
  - < 768px: off-canvas drawer.
  - 768px to 1023px: icon rail by default.
  - >= 1024px: expanded by default.
  The toggle works at any width >= 768px. A manual choice wins over the automatic default and
  persists in localStorage: no stored value = automatic, '1' = collapsed, '0' = expanded.
  Automatic means collapsed iff the viewport is narrower than 1024px.

  LAYOUT CONTRACT
  - Sidebar is position: fixed; the parent shell offsets the content by the sidebar width.
  - Emits `collapsed-change` (boolean) on mount and whenever the EFFECTIVE value changes
    (manual choice if set, otherwise automatic), including when the viewport crosses 1024px.
  - Tablet overlay: when the user expands the sidebar between 768px and 1023px, it overlays the
    content instead of pushing it, to avoid cramped content. The parent therefore must NOT follow
    `collapsed` in that range: content margin-left stays at var(--sidebar-width-collapsed). The
    expanded sidebar gets var(--shadow-md) and sits above content (done in this component).
  - On mobile (< 768px) the sidebar is a drawer and a slim top bar (--mobile-bar-height high) is rendered
    by this component; content needs margin-left: 0 and padding-top: var(--mobile-bar-height).

  App.vue usage:

    <script setup>
    import { ref } from 'vue'
    import AppSidebar from './components/AppSidebar.vue'
    const collapsed = ref(false)
    </script>

    <template>
      <div class="app-shell">
        <AppSidebar @collapsed-change="collapsed = $event">
          <template #footer><!-- profile menu / language switcher --></template>
        </AppSidebar>
        <main class="app-content" :class="{ 'is-collapsed': collapsed }">
          <router-view />
        </main>
      </div>
    </template>

    <style>
    .app-shell { display: flex; min-height: 100vh; }
    .app-content { flex: 1; min-width: 0; margin-left: var(--sidebar-width);
                   transition: margin-left var(--transition); }
    .app-content.is-collapsed { margin-left: var(--sidebar-width-collapsed); }
    /* 768px-1023px (1024px = desktop breakpoint): content never follows the sidebar, which overlays */
    @media (min-width: 768px) and (max-width: 1023px) {
      .app-content, .app-content.is-collapsed { margin-left: var(--sidebar-width-collapsed); }
    }
    @media (max-width: 767px) {
      .app-content, .app-content.is-collapsed { margin-left: 0; padding-top: var(--mobile-bar-height); }
    }
    @media (prefers-reduced-motion: reduce) { .app-content { transition: none; } }
    </style>
-->
<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { useRoute } from 'vue-router'

// ADOPTER: replace with the app's routes. `icon` must be a key of `icons` below.
// Labels are plain strings; if the app uses vue-i18n, swap in t('nav.dashboard') etc.
// (call useI18n() and make navItems a computed so labels react to locale changes).
const navItems = [
  { to: '/', label: 'Dashboard', icon: 'dashboard' },
  { to: '/inventory', label: 'Inventory', icon: 'inventory' },
  { to: '/orders', label: 'Orders', icon: 'orders' },
  { to: '/spending', label: 'Spending', icon: 'spending' },
  { to: '/demand', label: 'Demand', icon: 'demand' },
  { to: '/restocking', label: 'Restocking', icon: 'restocking' },
  { to: '/reports', label: 'Reports', icon: 'reports' },
]

const STORAGE_KEY = 'app-sidebar-collapsed'
const emit = defineEmits(['collapsed-change'])

// 20x20 stroke icons, each an array of path data, drawn with currentColor.
const icons = {
  dashboard: ['M3 3h6v6H3z', 'M11 3h6v6h-6z', 'M3 11h6v6H3z', 'M11 11h6v6h-6z'],
  inventory: ['M3 6l7-3 7 3v8l-7 3-7-3z', 'M3 6l7 3 7-3', 'M10 9v8'],
  orders: ['M7 3h6v2H7z', 'M13 4h2a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1h2', 'M7 10h6', 'M7 13h4'],
  spending: ['M3 6a1 1 0 0 1 1-1h11v3', 'M3 6v9a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8a1 1 0 0 0-1-1H4', 'M13 11.5h2'],
  demand: ['M2 14l5-5 3 3 7-7', 'M12 5h5v5'],
  restocking: ['M16 10a6 6 0 0 0-10.5-4L4 7.5', 'M4 4v3.5h3.5', 'M4 10a6 6 0 0 0 10.5 4L16 12.5', 'M16 16v-3.5h-3.5'],
  reports: ['M5 2h7l4 4v11a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1z', 'M12 2v4h4', 'M7 10h6', 'M7 13h6'],
  chevron: ['M12 5l-5 5 5 5'],
  menu: ['M3 5h14', 'M3 10h14', 'M3 15h14'],
  close: ['M5 5l10 10', 'M15 5L5 15'],
}

const route = useRoute()
const drawerOpen = ref(false)

// 1024px = desktop breakpoint: at or above it the sidebar is expanded by default.
const desktopQuery = ref(null)
const isDesktop = ref(true)
// Manual choice: null = automatic, true = collapsed, false = expanded.
const manualCollapsed = ref(null)
// Effective value exposed to the template and emitted to the parent.
const collapsed = computed(() => manualCollapsed.value ?? !isDesktop.value)

// Storage can throw (private mode, blocked cookies): fall back to automatic / in-memory state.
function readManual() {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    return stored === '1' ? true : stored === '0' ? false : null
  } catch {
    return null
  }
}
function writeManual(value) {
  try {
    localStorage.setItem(STORAGE_KEY, value ? '1' : '0')
  } catch {
    /* ignore: preference just won't persist */
  }
}

function toggleCollapsed() {
  manualCollapsed.value = !collapsed.value
  writeManual(manualCollapsed.value)
  emit('collapsed-change', collapsed.value)
}

// Re-emit only when the effective value changes because the viewport crossed 1024px.
function onDesktopChange(event) {
  const before = collapsed.value
  isDesktop.value = event.matches
  if (collapsed.value !== before) emit('collapsed-change', collapsed.value)
}

// Exact match for the root route, prefix match for everything else.
function isActive(to) {
  return to === '/' ? route.path === '/' : route.path.startsWith(to)
}

function onKeydown(event) {
  if (event.key === 'Escape') drawerOpen.value = false
}

watch(() => route.path, () => { drawerOpen.value = false })

onMounted(() => {
  manualCollapsed.value = readManual()
  desktopQuery.value = window.matchMedia('(min-width: 1024px)')
  isDesktop.value = desktopQuery.value.matches
  desktopQuery.value.addEventListener('change', onDesktopChange)
  emit('collapsed-change', collapsed.value)
  window.addEventListener('keydown', onKeydown)
})
onBeforeUnmount(() => {
  desktopQuery.value?.removeEventListener('change', onDesktopChange)
  window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <!-- Mobile top bar: hidden on desktop via CSS -->
  <header class="mobile-bar">
    <button
      type="button"
      class="icon-button"
      aria-label="Open navigation"
      :aria-expanded="drawerOpen"
      aria-controls="app-sidebar"
      @click="drawerOpen = true"
    >
      <svg class="icon" viewBox="0 0 20 20" aria-hidden="true">
        <path v-for="d in icons.menu" :key="d" :d="d" />
      </svg>
    </button>
    <slot name="brand"><span class="brand-text">App name</span></slot>
  </header>

  <div v-if="drawerOpen" class="overlay" @click="drawerOpen = false"></div>

  <aside
    id="app-sidebar"
    class="sidebar"
    :class="{ 'is-collapsed': collapsed, 'is-open': drawerOpen }"
    aria-label="Primary"
  >
    <div class="sidebar-top">
      <div class="brand">
        <slot name="brand"><span class="brand-text">App name</span></slot>
      </div>
      <button
        type="button"
        class="icon-button close-button"
        aria-label="Close navigation"
        @click="drawerOpen = false"
      >
        <svg class="icon" viewBox="0 0 20 20" aria-hidden="true">
          <path v-for="d in icons.close" :key="d" :d="d" />
        </svg>
      </button>
    </div>

    <nav class="nav">
      <ul class="nav-list">
        <li v-for="item in navItems" :key="item.to">
          <router-link
            :to="item.to"
            class="nav-item"
            :class="{ 'is-active': isActive(item.to) }"
            :aria-current="isActive(item.to) ? 'page' : undefined"
            :aria-label="item.label"
          >
            <svg class="icon" viewBox="0 0 20 20" aria-hidden="true">
              <path v-for="d in icons[item.icon]" :key="d" :d="d" />
            </svg>
            <span class="nav-label">{{ item.label }}</span>
            <span class="tooltip" aria-hidden="true">{{ item.label }}</span>
          </router-link>
        </li>
      </ul>
    </nav>

    <div class="sidebar-bottom">
      <slot name="footer"></slot>
      <button
        type="button"
        class="nav-item collapse-toggle"
        :aria-label="collapsed ? 'Expand sidebar' : 'Collapse sidebar'"
        :aria-expanded="!collapsed"
        @click="toggleCollapsed"
      >
        <svg class="icon chevron" :class="{ 'is-flipped': collapsed }" viewBox="0 0 20 20" aria-hidden="true">
          <path v-for="d in icons.chevron" :key="d" :d="d" />
        </svg>
        <span class="nav-label">Collapse</span>
      </button>
    </div>
  </aside>
</template>

<style scoped>
.sidebar {
  position: fixed;
  inset: 0 auto 0 0;
  z-index: 40;
  display: flex;
  flex-direction: column;
  width: var(--sidebar-width);
  padding: var(--space-3);
  box-sizing: border-box;
  background: var(--sidebar-bg);
  color: var(--sidebar-text);
  transition: width var(--transition), transform var(--transition);
}

.sidebar-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--space-2);
  margin-bottom: var(--space-4);
}
.brand { min-width: 0; overflow: hidden; white-space: nowrap; }
.brand-text {
  font-size: var(--text-lg);
  font-weight: var(--weight-semibold);
  color: var(--sidebar-text-active);
}

.nav { flex: 1; overflow-y: auto; }
.nav-list { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--space-1); }

.nav-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: var(--space-3);
  width: 100%;
  padding: var(--space-3);
  box-sizing: border-box;
  border: 0;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--sidebar-text);
  font: inherit;
  font-size: var(--text-sm);
  font-weight: var(--weight-medium);
  text-decoration: none;
  cursor: pointer;
  transition: background var(--transition), color var(--transition);
}
.nav-item:hover { background: var(--sidebar-item-hover); color: var(--sidebar-text-active); }
.nav-item.is-active { background: var(--sidebar-item-active); color: var(--sidebar-text-active); }

.icon {
  flex: none;
  width: 20px;
  height: 20px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.5;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.nav-label { white-space: nowrap; overflow: hidden; }
.chevron { transition: transform var(--transition); }
.chevron.is-flipped { transform: rotate(180deg); }

.sidebar-bottom {
  display: grid;
  gap: var(--space-2);
  padding-top: var(--space-3);
  border-top: 1px solid var(--sidebar-item-hover);
}

.icon-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: var(--space-2);
  border: 0;
  border-radius: var(--radius-md);
  background: transparent;
  color: inherit;
  cursor: pointer;
}

/* Visible keyboard focus on every interactive element */
.nav-item:focus-visible,
.icon-button:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 2px;
}

/* Tooltip: CSS-only, shown only when collapsed on desktop */
.tooltip {
  display: none;
  position: absolute;
  left: calc(100% + var(--space-2));
  top: 50%;
  transform: translateY(-50%);
  padding: var(--space-1) var(--space-2);
  border-radius: var(--radius-sm);
  background: var(--color-text);
  color: var(--color-surface);
  font-size: var(--text-xs);
  white-space: nowrap;
  pointer-events: none;
  box-shadow: var(--shadow-md);
}

.mobile-bar, .overlay, .close-button { display: none; }

/* Desktop: collapsed state applies only here, so mobile always shows labels */
@media (min-width: 768px) {
  .sidebar.is-collapsed { width: var(--sidebar-width-collapsed); }
  .sidebar.is-collapsed .nav-label,
  .sidebar.is-collapsed .brand { display: none; }
  .sidebar.is-collapsed .sidebar-top { justify-content: center; }
  .sidebar.is-collapsed .nav-item { justify-content: center; }
  .sidebar.is-collapsed .nav-item:hover .tooltip,
  .sidebar.is-collapsed .nav-item:focus-visible .tooltip { display: block; }
  .sidebar.is-collapsed .nav { overflow: visible; }
}

/* Tablet (768px-1023px; 1024px = desktop breakpoint): an expanded sidebar overlays the content.
   The parent keeps its margin at the rail width, so lift the sidebar above content with a shadow. */
@media (min-width: 768px) and (max-width: 1023px) {
  .sidebar:not(.is-collapsed) { z-index: 50; box-shadow: var(--shadow-md); }
}

/* Mobile: off-canvas drawer + slim top bar */
@media (max-width: 767px) {
  .sidebar { transform: translateX(-100%); box-shadow: var(--shadow-md); }
  .sidebar.is-open { transform: translateX(0); }
  .collapse-toggle { display: none; }
  .close-button { display: inline-flex; }

  .mobile-bar {
    position: fixed;
    inset: 0 0 auto 0;
    z-index: 30;
    display: flex;
    align-items: center;
    gap: var(--space-3);
    height: var(--mobile-bar-height);
    padding: 0 var(--space-3);
    box-sizing: border-box;
    background: var(--sidebar-bg);
    color: var(--sidebar-text-active);
  }
  .overlay {
    display: block;
    position: fixed;
    inset: 0;
    z-index: 35;
    background: var(--color-text);
    opacity: 0.5;
  }
}

@media (prefers-reduced-motion: reduce) {
  .sidebar, .nav-item, .chevron { transition: none; }
}
</style>
