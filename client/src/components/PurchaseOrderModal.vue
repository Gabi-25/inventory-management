<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="isOpen && backlogItem" class="modal-overlay" @click="close">
        <div class="modal-container" @click.stop>
          <div class="modal-header">
            <h3 class="modal-title">{{ mode === 'create' ? t('purchaseOrder.createTitle') : t('purchaseOrder.viewTitle') }}</h3>
            <button class="close-button" @click="close">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
                <path d="M15 5L5 15M5 5L15 15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
              </svg>
            </button>
          </div>

          <div class="modal-body">
            <div class="item-summary">
              <div class="item-name">{{ translateProductName(backlogItem.item_name) }}</div>
              <div class="item-sku">{{ backlogItem.item_sku }}</div>
            </div>

            <div v-if="error" class="error-message">{{ error }}</div>

            <!-- Create mode -->
            <form v-if="mode === 'create'" id="po-form" class="po-form" @submit.prevent="submit">
              <label class="field">
                <span class="field-label">{{ t('purchaseOrder.supplier') }}</span>
                <input v-model.trim="form.supplier_name" type="text" required />
              </label>
              <div class="field-row">
                <label class="field">
                  <span class="field-label">{{ t('purchaseOrder.quantity') }}</span>
                  <input v-model.number="form.quantity" type="number" min="1" step="1" required />
                </label>
                <label class="field">
                  <span class="field-label">{{ t('purchaseOrder.unitCost') }}</span>
                  <input v-model.number="form.unit_cost" type="number" min="0.01" step="0.01" required />
                </label>
              </div>
              <label class="field">
                <span class="field-label">{{ t('purchaseOrder.expectedDelivery') }}</span>
                <input v-model="form.expected_delivery_date" type="date" required />
              </label>
              <label class="field">
                <span class="field-label">{{ t('purchaseOrder.notes') }}</span>
                <textarea v-model="form.notes" rows="3"></textarea>
              </label>
            </form>

            <!-- View mode -->
            <div v-else>
              <div v-if="loading" class="loading-text">{{ t('purchaseOrder.loading') }}</div>
              <dl v-else-if="purchaseOrder" class="po-details">
                <div class="detail"><dt>{{ t('purchaseOrder.poNumber') }}</dt><dd>{{ purchaseOrder.id }}</dd></div>
                <div class="detail"><dt>{{ t('purchaseOrder.status') }}</dt><dd>{{ purchaseOrder.status }}</dd></div>
                <div class="detail"><dt>{{ t('purchaseOrder.supplier') }}</dt><dd>{{ purchaseOrder.supplier_name }}</dd></div>
                <div class="detail"><dt>{{ t('purchaseOrder.quantity') }}</dt><dd>{{ purchaseOrder.quantity.toLocaleString() }}</dd></div>
                <div class="detail"><dt>{{ t('purchaseOrder.unitCost') }}</dt><dd>{{ formatCurrencyWithDecimals(purchaseOrder.unit_cost, currentCurrency, 2) }}</dd></div>
                <div class="detail"><dt>{{ t('purchaseOrder.total') }}</dt><dd>{{ formatCurrencyWithDecimals(purchaseOrder.quantity * purchaseOrder.unit_cost, currentCurrency, 2) }}</dd></div>
                <div class="detail"><dt>{{ t('purchaseOrder.expectedDelivery') }}</dt><dd>{{ purchaseOrder.expected_delivery_date }}</dd></div>
                <div class="detail"><dt>{{ t('purchaseOrder.createdDate') }}</dt><dd>{{ purchaseOrder.created_date }}</dd></div>
                <div v-if="purchaseOrder.notes" class="detail full"><dt>{{ t('purchaseOrder.notes') }}</dt><dd>{{ purchaseOrder.notes }}</dd></div>
              </dl>
            </div>
          </div>

          <div class="modal-footer">
            <button class="btn-secondary" type="button" @click="close">
              {{ mode === 'create' ? t('purchaseOrder.cancel') : t('purchaseOrder.close') }}
            </button>
            <button v-if="mode === 'create'" class="btn-primary" type="submit" form="po-form" :disabled="submitting">
              {{ submitting ? t('purchaseOrder.submitting') : t('purchaseOrder.submit') }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ref, reactive, watch } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'

const { t, currentCurrency, translateProductName } = useI18n()

const props = defineProps({
  isOpen: { type: Boolean, default: false },
  backlogItem: { type: Object, default: null },
  mode: { type: String, default: 'create' }
})

const emit = defineEmits(['close', 'po-created'])

const form = reactive({
  supplier_name: '',
  quantity: 1,
  unit_cost: null,
  expected_delivery_date: '',
  notes: ''
})
const purchaseOrder = ref(null)
const loading = ref(false)
const submitting = ref(false)
const error = ref('')

const reset = () => {
  error.value = ''
  purchaseOrder.value = null
  form.supplier_name = ''
  // Default to the shortfall; never below 1 so the field stays valid
  form.quantity = Math.max(1, props.backlogItem.quantity_needed - props.backlogItem.quantity_available)
  form.unit_cost = null
  form.expected_delivery_date = ''
  form.notes = ''
}

const loadPO = async () => {
  // Remember which item this request is for: if the modal is reopened for another
  // item before a slow response arrives, that stale response is dropped
  const requestedId = props.backlogItem.id
  const isCurrent = () => props.isOpen && props.backlogItem?.id === requestedId
  loading.value = true
  try {
    const po = await api.getPurchaseOrderByBacklogItem(requestedId)
    if (isCurrent()) purchaseOrder.value = po
  } catch (err) {
    if (!isCurrent()) return
    console.error('Failed to load purchase order:', err)
    error.value = t('purchaseOrder.loadFailed')
  } finally {
    if (isCurrent()) loading.value = false
  }
}

// Re-initialise every time the modal opens (or switches item/mode)
watch(
  () => [props.isOpen, props.backlogItem, props.mode],
  () => {
    if (!props.isOpen || !props.backlogItem) return
    reset()
    if (props.mode === 'view') loadPO()
  },
  { immediate: true }
)

const submit = async () => {
  if (submitting.value) return
  error.value = ''
  if (!(form.quantity > 0) || !(form.unit_cost > 0)) {
    error.value = t('purchaseOrder.invalidValues')
    return
  }
  submitting.value = true
  try {
    const po = await api.createPurchaseOrder({
      backlog_item_id: props.backlogItem.id,
      supplier_name: form.supplier_name,
      quantity: form.quantity,
      unit_cost: form.unit_cost,
      expected_delivery_date: form.expected_delivery_date,
      notes: form.notes || null
    })
    emit('po-created', po)
  } catch (err) {
    console.error('Failed to create purchase order:', err)
    // 409 = the backlog item already has a PO; otherwise prefer the server's message
    const detail = err.response?.data?.detail
    error.value = err.response?.status === 409
      ? t('purchaseOrder.alreadyExists')
      : (typeof detail === 'string' ? detail : t('purchaseOrder.createFailed'))
  } finally {
    submitting.value = false
  }
}

const close = () => {
  emit('close')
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
  max-width: 560px;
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
  align-items: center;
  justify-content: center;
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
  padding: 1.5rem;
}

.item-summary {
  padding-bottom: 1rem;
  margin-bottom: 1.25rem;
  border-bottom: 1px solid #e2e8f0;
}

.item-name {
  font-size: 1.125rem;
  font-weight: 700;
  color: #0f172a;
}

.item-sku {
  font-size: 0.813rem;
  color: #64748b;
  font-family: 'Monaco', 'Courier New', monospace;
}

.error-message {
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #991b1b;
  padding: 0.75rem 1rem;
  border-radius: 8px;
  margin-bottom: 1rem;
  font-size: 0.875rem;
}

.loading-text {
  color: #64748b;
  font-size: 0.938rem;
}

.po-form {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.field-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1rem;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.field-label {
  font-size: 0.75rem;
  font-weight: 600;
  color: #475569;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.field input,
.field textarea {
  padding: 0.5rem 0.75rem;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-size: 0.875rem;
  font-family: inherit;
  color: #0f172a;
  background: white;
}

.field input:focus,
.field textarea:focus {
  outline: none;
  border-color: #2563eb;
  box-shadow: 0 0 0 2px #dbeafe;
}

.po-details {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1rem;
}

.detail dt {
  font-size: 0.75rem;
  font-weight: 600;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 0.25rem;
}

.detail dd {
  font-size: 0.938rem;
  color: #0f172a;
  font-weight: 500;
  overflow-wrap: anywhere;
}

.detail.full {
  grid-column: 1 / -1;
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
  background: #2563eb;
  border: 1px solid #2563eb;
  color: white;
}

.btn-primary:hover:not(:disabled) {
  background: #1d4ed8;
}

.btn-primary:disabled {
  background: #94a3b8;
  border-color: #94a3b8;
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
</style>
