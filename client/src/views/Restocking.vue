<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="initializing" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="initError" class="error">{{ initError }}</div>
    <div v-else>
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.budget') }}</h3>
          <span class="budget-value">{{ money(budget, 0) }}</span>
        </div>
        <input
          class="budget-slider"
          type="range"
          min="0"
          :max="sliderMax"
          :step="STEP"
          :value="budget"
          :aria-label="t('restocking.budget')"
          @input="onBudgetInput"
        />
        <div class="slider-scale">
          <span>{{ money(0, 0) }}</span>
          <span>{{ t('restocking.budgetHint', { max: money(maxUsefulBudget, 0) }) }}</span>
          <span>{{ money(sliderMax, 0) }}</span>
        </div>
      </div>

      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.selectedTotal') }}</div>
          <div class="stat-value">{{ money(selectedTotal) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.budgetRemaining') }}</div>
          <div class="stat-value">{{ money(budgetRemaining) }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.longestLeadTime') }}</div>
          <div class="stat-value">{{ t('restocking.days', { count: longestLeadTime }) }}</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.recommendations') }} ({{ items.length }})</h3>
          <button
            class="place-order-btn"
            type="button"
            :disabled="selectedItems.length === 0 || submitting || fetching"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placing') : t('restocking.placeOrder') }}
          </button>
        </div>

        <div v-if="orderError" class="error">{{ orderError }}</div>
        <div v-if="confirmation" class="confirmation">
          <span>{{ t('restocking.orderPlaced', { number: confirmation.number, date: confirmation.date }) }}</span>
          <router-link to="/orders">{{ t('restocking.viewOrders') }}</router-link>
        </div>
        <div v-if="loadError" class="error">{{ loadError }}</div>

        <div v-if="items.length === 0 && !loadError" class="empty-state">
          {{ maxUsefulBudget === 0 ? t('restocking.allCovered') : t('restocking.empty') }}
        </div>
        <div v-else-if="items.length > 0" class="table-container" :class="{ stale: fetching }">
          <table>
            <thead>
              <tr>
                <th class="col-check"><span class="sr-only">{{ t('restocking.table.select') }}</span></th>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.item') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th class="num">{{ t('restocking.table.shortfall') }}</th>
                <th class="num">{{ t('restocking.table.quantity') }}</th>
                <th class="num">{{ t('restocking.table.unitCost') }}</th>
                <th class="num">{{ t('restocking.table.lineTotal') }}</th>
                <th class="num">{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in items" :key="item.sku">
                <td class="col-check">
                  <input
                    type="checkbox"
                    :checked="selectedSkus.has(item.sku)"
                    :aria-label="item.sku"
                    @change="toggleSku(item.sku)"
                  />
                </td>
                <td><strong>{{ item.sku }}</strong></td>
                <td>{{ translateProductName(item.name) }}</td>
                <td>
                  <span :class="['badge', item.trend]">{{ t(`trends.${item.trend}`) }}</span>
                </td>
                <td class="num">{{ item.shortfall }}</td>
                <td class="num">{{ item.quantity }}</td>
                <td class="num">{{ money(item.unit_cost) }}</td>
                <td class="num"><strong>{{ money(item.line_total) }}</strong></td>
                <td class="num">{{ item.lead_time_days }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'

const STEP = 500
const DEBOUNCE_MS = 250

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, currentLocale, translateProductName } = useI18n()

    const initializing = ref(true)
    const initError = ref(null)
    const loadError = ref(null)
    const fetching = ref(false)

    const maxUsefulBudget = ref(0)
    const budget = ref(0)
    const items = ref([])
    const selectedSkus = ref(new Set())

    const submitting = ref(false)
    const orderError = ref(null)
    const confirmation = ref(null)

    // Slider upper bound: max useful budget rounded up to the next step
    const sliderMax = computed(() => Math.ceil(maxUsefulBudget.value / STEP) * STEP)

    // Backend values are USD; formatCurrencyWithDecimals converts for JPY
    const money = (amount, decimals = 2) =>
      formatCurrencyWithDecimals(amount, currentCurrency.value, decimals)

    const selectedItems = computed(() => items.value.filter(i => selectedSkus.value.has(i.sku)))
    const selectedTotal = computed(() => selectedItems.value.reduce((sum, i) => sum + i.line_total, 0))
    const budgetRemaining = computed(() => budget.value - selectedTotal.value)
    const longestLeadTime = computed(() =>
      selectedItems.value.reduce((max, i) => Math.max(max, i.lead_time_days), 0)
    )

    let debounceTimer = null
    let requestSeq = 0
    let unmounted = false

    const fetchRecommendations = async () => {
      // Responses can arrive out of order while the slider moves. Only the latest
      // request may update state, otherwise an older budget could overwrite a newer one.
      const seq = ++requestSeq
      const requestedBudget = budget.value
      fetching.value = true
      try {
        const data = await api.getRestockRecommendations(requestedBudget)
        if (seq !== requestSeq || unmounted) return
        items.value = data.items
        // Submitted orders shrink the remaining shortfall, so the useful maximum
        // drops after each order; keep the slider range and value in step with it.
        maxUsefulBudget.value = data.max_useful_budget
        if (budget.value > sliderMax.value) budget.value = sliderMax.value
        // A new recommendation set invalidates any manual unticking: reset to all selected
        selectedSkus.value = new Set(data.items.map(i => i.sku))
        loadError.value = null
      } catch (err) {
        if (seq !== requestSeq || unmounted) return
        loadError.value = t('restocking.loadFailed')
        console.error('Recommendations load error:', err)
      } finally {
        if (seq === requestSeq) fetching.value = false
      }
    }

    const onBudgetInput = (event) => {
      budget.value = Number(event.target.value)
      confirmation.value = null
      // Mark as fetching during the debounce too: until the new set arrives, the
      // shown lines belong to the old budget, and ordering them against the new
      // (possibly lower) budget would be rejected by the server.
      fetching.value = true
      clearTimeout(debounceTimer)
      debounceTimer = setTimeout(fetchRecommendations, DEBOUNCE_MS)
    }

    const toggleSku = (sku) => {
      // Replace the Set so the change is reactive
      const next = new Set(selectedSkus.value)
      if (next.has(sku)) next.delete(sku)
      else next.add(sku)
      selectedSkus.value = next
    }

    const formatDate = (dateString) => {
      const date = new Date(dateString)
      if (!dateString || isNaN(date.getTime())) return '-'
      return date.toLocaleDateString(currentLocale.value === 'ja' ? 'ja-JP' : 'en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric'
      })
    }

    const placeOrder = async () => {
      if (submitting.value || fetching.value || selectedItems.value.length === 0) return
      submitting.value = true
      orderError.value = null
      confirmation.value = null
      try {
        const order = await api.createRestockOrder({
          budget: budget.value,
          lines: selectedItems.value.map(i => ({ sku: i.sku, quantity: i.quantity }))
        })
        confirmation.value = {
          number: order.order_number,
          date: formatDate(order.expected_delivery)
        }
        clearTimeout(debounceTimer)
        await fetchRecommendations()
      } catch (err) {
        // Backend returns a human-readable `detail` for 400s; 422 detail is an array, so fall back
        const detail = err.response?.data?.detail
        orderError.value = typeof detail === 'string' ? detail : t('restocking.orderFailed')
        console.error('Place order error:', err)
      } finally {
        submitting.value = false
      }
    }

    const init = async () => {
      try {
        // Budget 0 returns no items but tells us max_useful_budget for the slider range
        const probe = await api.getRestockRecommendations(0)
        maxUsefulBudget.value = probe.max_useful_budget
        budget.value = Math.round(sliderMax.value / 2 / STEP) * STEP
        initializing.value = false
        await fetchRecommendations()
      } catch (err) {
        initError.value = t('restocking.loadFailed')
        console.error('Restocking init error:', err)
        initializing.value = false
      }
    }

    onMounted(init)
    onBeforeUnmount(() => {
      unmounted = true
      clearTimeout(debounceTimer)
    })

    return {
      t,
      STEP,
      initializing,
      initError,
      loadError,
      fetching,
      maxUsefulBudget,
      budget,
      sliderMax,
      items,
      selectedSkus,
      selectedItems,
      selectedTotal,
      budgetRemaining,
      longestLeadTime,
      submitting,
      orderError,
      confirmation,
      money,
      translateProductName,
      onBudgetInput,
      toggleSku,
      placeOrder
    }
  }
}
</script>

<style scoped>
.budget-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.025em;
}

.budget-slider {
  width: 100%;
  accent-color: #2563eb;
  cursor: pointer;
}

.slider-scale {
  display: flex;
  justify-content: space-between;
  margin-top: 0.5rem;
  font-size: 0.813rem;
  color: #64748b;
}

.place-order-btn {
  padding: 0.5rem 1.25rem;
  background: #0f172a;
  color: white;
  border: none;
  border-radius: 6px;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 0.15s ease;
}

.place-order-btn:hover:not(:disabled) {
  background: #1e293b;
}

.place-order-btn:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.confirmation {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  color: #065f46;
  padding: 1rem;
  border-radius: 8px;
  margin: 1rem 0;
  font-size: 0.938rem;
}

.confirmation a {
  color: #065f46;
  font-weight: 600;
}

.empty-state {
  text-align: center;
  padding: 2rem;
  color: #64748b;
  font-size: 0.938rem;
}

/* Dim the table while a newer recommendation set is loading */
.stale {
  opacity: 0.6;
}

.num {
  text-align: right;
}

.col-check {
  width: 40px;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
}
</style>
