<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="isOpen && backlogItem" class="modal-overlay" @click="close">
        <div class="modal-container" role="dialog" aria-modal="true" @click.stop>
          <div class="modal-header">
            <h3 class="modal-title">
              {{ mode === 'view' ? t('purchaseOrder.viewTitle') : t('purchaseOrder.createTitle') }}
            </h3>
            <button class="close-button" :aria-label="t('common.close')" @click="close">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
                <path d="M15 5L5 15M5 5L15 15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
              </svg>
            </button>
          </div>

          <div class="modal-body">
            <!-- Item summary (both modes) -->
            <div class="item-summary">
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.sku') }}</div>
                <div class="info-value mono">{{ backlogItem.item_sku }}</div>
              </div>
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.orderId') }}</div>
                <div class="info-value mono">{{ backlogItem.order_id }}</div>
              </div>
              <div class="info-item wide">
                <div class="info-label">{{ t('purchaseOrder.product') }}</div>
                <div class="info-value">{{ translateProductName(backlogItem.item_name) }}</div>
              </div>
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.shortfall') }}</div>
                <div class="info-value">{{ shortfall }} {{ t('purchaseOrder.units') }}</div>
              </div>
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.priority') }}</div>
                <div class="info-value">
                  <span :class="['badge', String(backlogItem.priority).toLowerCase()]">
                    {{ translatePriority(backlogItem.priority) }}
                  </span>
                </div>
              </div>
            </div>

            <!-- View mode -->
            <template v-if="mode === 'view'">
              <div v-if="viewLoading" class="state-message">{{ t('common.loading') }}</div>
              <div v-else-if="viewError" class="state-message error">{{ viewError }}</div>
              <div v-else-if="po" class="info-grid">
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.supplier') }}</div>
                  <div class="info-value">{{ po.supplier_name }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.status') }}</div>
                  <div class="info-value">
                    <span :class="['badge', statusClass(po.status)]">{{ translateStatus(po.status) }}</span>
                  </div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.quantity') }}</div>
                  <div class="info-value">{{ po.quantity }} {{ t('purchaseOrder.units') }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.unitCostShort') }}</div>
                  <div class="info-value">{{ formatMoney(po.unit_cost) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.total') }}</div>
                  <div class="info-value strong">{{ formatMoney(po.quantity * po.unit_cost) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.expectedDelivery') }}</div>
                  <div class="info-value">{{ formatDate(po.expected_delivery_date) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.createdDate') }}</div>
                  <div class="info-value">{{ formatDate(po.created_date) }}</div>
                </div>
                <div class="info-item wide">
                  <div class="info-label">{{ t('purchaseOrder.notesShort') }}</div>
                  <div class="info-value notes">{{ po.notes || t('purchaseOrder.noNotes') }}</div>
                </div>
              </div>
            </template>

            <!-- Create mode -->
            <form v-else id="po-form" class="po-form" novalidate @submit.prevent="submit">
              <div class="form-group">
                <label for="po-supplier">{{ t('purchaseOrder.supplierName') }}</label>
                <input
                  id="po-supplier"
                  v-model="form.supplier_name"
                  type="text"
                  :placeholder="t('purchaseOrder.supplierPlaceholder')"
                  :disabled="submitting"
                />
                <div v-if="errors.supplier" class="field-error">{{ errors.supplier }}</div>
              </div>

              <div class="form-row">
                <div class="form-group">
                  <label for="po-quantity">{{ t('purchaseOrder.quantity') }}</label>
                  <input
                    id="po-quantity"
                    v-model.number="form.quantity"
                    type="number"
                    min="1"
                    step="1"
                    :disabled="submitting"
                  />
                  <div v-if="errors.quantity" class="field-error">{{ errors.quantity }}</div>
                </div>
                <div class="form-group">
                  <label for="po-unit-cost">{{ t('purchaseOrder.unitCost') }}</label>
                  <input
                    id="po-unit-cost"
                    v-model.number="form.unit_cost"
                    type="number"
                    min="0"
                    step="0.01"
                    :disabled="submitting"
                  />
                  <div v-if="errors.unitCost" class="field-error">{{ errors.unitCost }}</div>
                </div>
              </div>

              <div class="form-group">
                <label for="po-date">{{ t('purchaseOrder.expectedDelivery') }}</label>
                <input
                  id="po-date"
                  v-model="form.expected_delivery_date"
                  type="date"
                  :min="minDate"
                  :disabled="submitting"
                />
                <div v-if="errors.date" class="field-error">{{ errors.date }}</div>
              </div>

              <div class="form-group">
                <label for="po-notes">{{ t('purchaseOrder.notes') }}</label>
                <textarea id="po-notes" v-model="form.notes" rows="3" :disabled="submitting"></textarea>
              </div>

              <div class="total-row">
                <span class="info-label">{{ t('purchaseOrder.total') }}</span>
                <span class="total-value">{{ formatMoney(total, 'USD') }}</span>
              </div>
              <div class="hint">{{ t('purchaseOrder.totalUsdNote') }}</div>

              <div v-if="submitError" class="state-message error" role="alert">{{ submitError }}</div>
            </form>
          </div>

          <div class="modal-footer">
            <button type="button" class="btn-secondary" @click="close">{{ t('common.close') }}</button>
            <button
              v-if="mode !== 'view'"
              type="submit"
              form="po-form"
              class="btn-primary"
              :disabled="!isValid || submitting"
            >
              {{ submitting ? t('purchaseOrder.submitting') : t('purchaseOrder.submit') }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script>
import { ref, reactive, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'

const DEFAULT_LEAD_DAYS = 14

// Local-time YYYY-MM-DD (toISOString would shift the day for non-UTC users)
const toDateInputValue = (date) => {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

export default {
  name: 'PurchaseOrderModal',
  props: {
    isOpen: { type: Boolean, default: false },
    backlogItem: { type: Object, default: null },
    mode: { type: String, default: 'create', validator: (v) => ['create', 'view'].includes(v) }
  },
  emits: ['close', 'po-created'],
  setup(props, { emit }) {
    const { t, currentCurrency, translateProductName } = useI18n()

    const form = reactive({
      supplier_name: '',
      quantity: 1,
      unit_cost: 0,
      expected_delivery_date: '',
      notes: ''
    })
    const submitting = ref(false)
    const submitError = ref(null)
    const minDate = ref(toDateInputValue(new Date()))

    const po = ref(null)
    const viewLoading = ref(false)
    const viewError = ref(null)

    // Monotonic token: only the latest load/submit may update state, so a slow
    // response for a previously opened item cannot overwrite the current one.
    let loadToken = 0
    let submitToken = 0

    const shortfall = computed(() => {
      if (!props.backlogItem) return 0
      return Math.max(0, props.backlogItem.quantity_needed - props.backlogItem.quantity_available)
    })

    const total = computed(() => {
      const q = Number(form.quantity)
      const c = Number(form.unit_cost)
      return Number.isFinite(q) && Number.isFinite(c) ? q * c : 0
    })

    // Client-side validation mirrors the backend rules
    const errors = computed(() => {
      const e = {}
      if (!String(form.supplier_name || '').trim()) e.supplier = t('purchaseOrder.supplierRequired')
      const q = form.quantity
      if (typeof q !== 'number' || !Number.isInteger(q) || q < 1) e.quantity = t('purchaseOrder.quantityInvalid')
      const c = form.unit_cost
      if (typeof c !== 'number' || !Number.isFinite(c) || c < 0) e.unitCost = t('purchaseOrder.unitCostInvalid')
      const d = form.expected_delivery_date
      const parsed = new Date(`${d}T00:00:00`)
      if (!/^\d{4}-\d{2}-\d{2}$/.test(d || '') || isNaN(parsed.getTime()) || d < minDate.value) {
        e.date = t('purchaseOrder.dateInvalid')
      }
      return e
    })
    const isValid = computed(() => Object.keys(errors.value).length === 0)

    const resetForm = () => {
      const due = new Date()
      due.setDate(due.getDate() + DEFAULT_LEAD_DAYS)
      minDate.value = toDateInputValue(new Date())
      form.supplier_name = ''
      form.quantity = Math.max(1, shortfall.value)
      form.unit_cost = 0
      form.expected_delivery_date = toDateInputValue(due)
      form.notes = ''
      submitError.value = null
      submitting.value = false
    }

    const loadPO = async (item) => {
      const token = ++loadToken
      po.value = null
      viewError.value = null
      viewLoading.value = true
      try {
        const data = await api.getPurchaseOrderByBacklogItem(item.id)
        if (token !== loadToken) return
        po.value = data
      } catch (err) {
        if (token !== loadToken) return
        viewError.value = err?.response?.status === 404
          ? t('purchaseOrder.notFound')
          : t('purchaseOrder.loadError')
        if (err?.response?.status !== 404) console.error('PO load error:', err)
      } finally {
        if (token === loadToken) viewLoading.value = false
      }
    }

    const submit = async () => {
      if (!isValid.value || submitting.value || !props.backlogItem) return
      const token = ++submitToken
      const itemId = props.backlogItem.id
      submitting.value = true
      submitError.value = null
      try {
        const created = await api.createPurchaseOrder({
          backlog_item_id: itemId,
          supplier_name: form.supplier_name.trim(),
          quantity: form.quantity,
          unit_cost: form.unit_cost,
          expected_delivery_date: form.expected_delivery_date,
          notes: form.notes.trim() || null
        })
        // Ignore if the modal was closed/reopened for another item meanwhile
        // (the PO still exists server-side; the dashboard refreshes on next load).
        if (token !== submitToken) return
        emit('po-created', created)
      } catch (err) {
        if (token !== submitToken) return
        const detail = err?.response?.data?.detail
        // 409/404 carry a string detail; 422 carries an array, so use a generic message
        submitError.value = typeof detail === 'string' ? detail : t('purchaseOrder.genericError')
        if (typeof detail !== 'string') console.error('PO create error:', err)
      } finally {
        if (token === submitToken) submitting.value = false
      }
    }

    // (Re)initialise whenever the modal opens or the item/mode changes
    watch(
      () => [props.isOpen, props.backlogItem?.id, props.mode],
      ([open]) => {
        submitToken++
        loadToken++
        if (!open || !props.backlogItem) return
        if (props.mode === 'view') {
          loadPO(props.backlogItem)
        } else {
          resetForm()
        }
      },
      { immediate: true }
    )

    const close = () => emit('close')

    const onKeydown = (event) => {
      if (event.key === 'Escape' && props.isOpen) close()
    }
    onMounted(() => document.addEventListener('keydown', onKeydown))
    onBeforeUnmount(() => document.removeEventListener('keydown', onKeydown))

    // Backend amounts are USD. In JPY locale the shared util converts for display.
    // Pass 'USD' to force USD (used for the form total, whose inputs are USD).
    const formatMoney = (amount, currency = currentCurrency.value) => {
      const n = Number(amount)
      if (!Number.isFinite(n)) return 'N/A'
      return formatCurrencyWithDecimals(n, currency, 2)
    }

    const formatDate = (value) => {
      if (!value) return 'N/A'
      // Date-only strings parse as UTC; force local midnight to avoid off-by-one day
      const date = new Date(/^\d{4}-\d{2}-\d{2}$/.test(value) ? `${value}T00:00:00` : value)
      if (isNaN(date.getTime())) return 'N/A'
      return date.toLocaleDateString(currentCurrency.value === 'JPY' ? 'ja-JP' : 'en-US', {
        year: 'numeric', month: 'long', day: 'numeric'
      })
    }

    const translatePriority = (priority) => {
      const key = String(priority || '').toLowerCase()
      return ['high', 'medium', 'low'].includes(key) ? t(`priority.${key}`) : priority
    }

    const STATUS_KEYS = {
      pending: 'statusPending',
      ordered: 'statusOrdered',
      received: 'statusReceived',
      cancelled: 'statusCancelled'
    }
    const translateStatus = (status) => {
      const key = STATUS_KEYS[String(status || '').toLowerCase()]
      return key ? t(`purchaseOrder.${key}`) : status
    }
    const statusClass = (status) => {
      const s = String(status || '').toLowerCase()
      return `status-${STATUS_KEYS[s] ? s : 'other'}`
    }

    return {
      t, currentCurrency, translateProductName, form, submitting, submitError, minDate,
      po, viewLoading, viewError, shortfall, total, errors, isValid,
      submit, close, formatMoney, formatDate, translatePriority, translateStatus, statusClass
    }
  }
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 2000;
  padding: 1rem;
}

.modal-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.15);
  max-width: 640px;
  width: 100%;
  max-height: 90vh;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.modal-title {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.025em;
}

.close-button {
  background: none;
  border: none;
  color: #64748b;
  cursor: pointer;
  padding: 0.5rem;
  display: flex;
  border-radius: 6px;
  transition: all 0.15s ease;
}

.close-button:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 1.5rem 2rem;
}

.item-summary,
.info-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1rem 1.5rem;
}

.item-summary {
  padding: 1rem 1.25rem;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  margin-bottom: 1.5rem;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  min-width: 0;
}

.info-item.wide {
  grid-column: 1 / -1;
}

.info-label {
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #64748b;
}

.info-value {
  font-size: 0.938rem;
  color: #0f172a;
  font-weight: 500;
  overflow-wrap: anywhere;
}

.info-value.mono {
  font-family: 'Monaco', 'Courier New', monospace;
  color: #2563eb;
}

.info-value.strong {
  font-weight: 700;
}

.info-value.notes {
  white-space: pre-wrap;
}

.badge {
  display: inline-block;
  padding: 0.25rem 0.625rem;
  border-radius: 6px;
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.025em;
}

.badge.high { background: #fecaca; color: #991b1b; }
.badge.medium { background: #fed7aa; color: #92400e; }
.badge.low { background: #dbeafe; color: #1e40af; }
.badge.status-pending { background: #fef3c7; color: #92400e; }
.badge.status-ordered { background: #dbeafe; color: #1e40af; }
.badge.status-received { background: #dcfce7; color: #166534; }
.badge.status-cancelled { background: #fecaca; color: #991b1b; }
.badge.status-other { background: #f1f5f9; color: #334155; }

.po-form {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.form-row {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1rem;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.form-group label {
  font-size: 0.813rem;
  font-weight: 600;
  color: #334155;
}

.form-group input,
.form-group textarea {
  padding: 0.625rem 0.75rem;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-size: 0.875rem;
  font-family: inherit;
  color: #0f172a;
  background: white;
}

.form-group input:focus,
.form-group textarea:focus {
  outline: none;
  border-color: #3b82f6;
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.15);
}

.form-group input:disabled,
.form-group textarea:disabled {
  background: #f1f5f9;
  color: #64748b;
}

.field-error {
  font-size: 0.75rem;
  color: #dc2626;
}

.total-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.875rem 1rem;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
}

.total-value {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
}

.hint {
  font-size: 0.75rem;
  color: #64748b;
  margin-top: -0.5rem;
}

.state-message {
  padding: 0.875rem 1rem;
  border-radius: 8px;
  font-size: 0.875rem;
  color: #64748b;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
}

.state-message.error {
  color: #991b1b;
  background: #fef2f2;
  border-color: #fecaca;
}

.modal-footer {
  padding: 1.25rem 1.5rem;
  border-top: 1px solid #e2e8f0;
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
}

.btn-secondary,
.btn-primary {
  padding: 0.625rem 1.25rem;
  border-radius: 8px;
  font-weight: 500;
  font-size: 0.875rem;
  cursor: pointer;
  transition: all 0.15s ease;
  font-family: inherit;
}

.btn-secondary {
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
  color: #334155;
}

.btn-secondary:hover {
  background: #e2e8f0;
  border-color: #cbd5e1;
}

.btn-primary {
  background: #0f172a;
  border: 1px solid #0f172a;
  color: white;
}

.btn-primary:hover:not(:disabled) {
  background: #1e293b;
}

.btn-primary:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.2s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}

.modal-enter-active .modal-container,
.modal-leave-active .modal-container {
  transition: transform 0.2s ease;
}

.modal-enter-from .modal-container,
.modal-leave-to .modal-container {
  transform: scale(0.95);
}
</style>
