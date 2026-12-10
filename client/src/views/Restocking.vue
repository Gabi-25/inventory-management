<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading && !recommendation" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error && !recommendation" class="error">{{ error }}</div>
    <div v-else-if="recommendation">
      <div class="card budget-card">
        <div class="budget-row">
          <label for="budget-slider" class="budget-label">{{ t('restocking.budget') }}</label>
          <span class="budget-value">{{ money(budget) }}</span>
        </div>
        <input
          id="budget-slider"
          v-model.number="budget"
          type="range"
          class="budget-slider"
          :min="recommendation.budget_min"
          :max="recommendation.budget_max"
          :step="recommendation.budget_step"
        />
        <div class="budget-scale">
          <span>{{ money(recommendation.budget_min) }}</span>
          <span>{{ money(recommendation.budget_max) }}</span>
        </div>
      </div>

      <div class="stats-grid">
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.selectedTotal') }}</div>
          <div class="stat-value">{{ money(recommendation.total_cost) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.remaining') }}</div>
          <div class="stat-value">{{ money(recommendation.remaining_budget) }}</div>
        </div>
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.itemsSelected') }}</div>
          <div class="stat-value">{{ recommendation.recommended.length }} / {{ totalItems }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('orders.submittedTable.leadTime') }}</div>
          <div class="stat-value">{{ orderLeadTime ? t('restocking.days', { days: orderLeadTime }) : '-' }}</div>
        </div>
      </div>

      <div v-if="placedOrder" class="notice success-notice">
        <span>{{ t('restocking.orderPlaced', { number: placedOrder.order_number, days: placedOrder.lead_time_days }) }}</span>
        <router-link to="/orders" class="notice-link">{{ t('restocking.viewInOrders') }}</router-link>
      </div>
      <div v-if="orderError" class="notice error-notice">{{ t('restocking.orderFailed') }}: {{ orderError }}</div>
      <!-- A failed refetch must be visible: the tables below are then stale -->
      <div v-if="error" class="notice error-notice">{{ error }}</div>

      <div class="card">
        <div class="card-header header-with-action">
          <h3 class="card-title">{{ t('restocking.recommended') }} ({{ recommendation.recommended.length }})</h3>
          <button
            class="place-order-btn"
            :disabled="!canPlaceOrder"
            @click="placeOrder"
          >
            {{ placing ? t('restocking.placing') : t('restocking.placeOrder') }}
          </button>
        </div>
        <p v-if="recommendation.recommended.length === 0" class="empty">{{ t('restocking.noneRecommended') }}</p>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.item') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th class="num">{{ t('restocking.table.growth') }}</th>
                <th class="num">{{ t('restocking.table.quantity') }}</th>
                <th class="num">{{ t('restocking.table.unitCost') }}</th>
                <th class="num">{{ t('restocking.table.lineTotal') }}</th>
                <th class="num">{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in recommendation.recommended" :key="item.item_sku">
                <td><strong>{{ item.item_sku }}</strong></td>
                <td>{{ translateProductName(item.item_name) }}</td>
                <td><span :class="['badge', item.trend]">{{ t(`trends.${item.trend}`) }}</span></td>
                <td class="num">{{ formatGrowth(item.growth_pct) }}</td>
                <td class="num">{{ item.quantity.toLocaleString() }}</td>
                <td class="num">{{ moneyExact(item.unit_cost) }}</td>
                <td class="num"><strong>{{ money(item.line_total) }}</strong></td>
                <td class="num">{{ t('restocking.days', { days: item.lead_time_days }) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div v-if="recommendation.skipped.length" class="card skipped-card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.skipped') }} ({{ recommendation.skipped.length }})</h3>
        </div>
        <p class="hint">{{ t('restocking.skippedHint') }}</p>
        <div class="table-container">
          <table>
            <tbody>
              <tr v-for="item in recommendation.skipped" :key="item.item_sku">
                <td><strong>{{ item.item_sku }}</strong></td>
                <td>{{ translateProductName(item.item_name) }}</td>
                <td><span :class="['badge', item.trend]">{{ t(`trends.${item.trend}`) }}</span></td>
                <td class="num">{{ item.quantity.toLocaleString() }}</td>
                <td class="num">{{ money(item.line_total) }}</td>
                <td class="num">{{ t('restocking.days', { days: item.lead_time_days }) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, translateProductName } = useI18n()

    const loading = ref(true)
    const error = ref(null)
    const recommendation = ref(null)
    // Budget is always held in USD; only the display is converted for JPY
    const budget = ref(null)

    const placing = ref(false)
    const placedOrder = ref(null)
    const orderError = ref(null)

    const money = (amount) => formatCurrency(amount, currentCurrency.value)
    const moneyExact = (amount) => formatCurrencyWithDecimals(amount, currentCurrency.value, 2)
    const formatGrowth = (pct) => `${pct > 0 ? '+' : ''}${pct.toFixed(1)}%`

    const totalItems = computed(() =>
      recommendation.value ? recommendation.value.recommended.length + recommendation.value.skipped.length : 0
    )

    // The order ships as one delivery, so it arrives with its slowest item
    const orderLeadTime = computed(() => {
      const items = recommendation.value?.recommended || []
      return items.length ? Math.max(...items.map(i => i.lead_time_days)) : 0
    })

    // Each slider move triggers a fetch; a request counter drops responses that
    // arrive out of order so a slow old response can't overwrite a newer one.
    let requestId = 0
    const loadRecommendations = async (value) => {
      const thisRequest = ++requestId
      try {
        loading.value = true
        const data = await api.getRestockRecommendations(value)
        if (thisRequest !== requestId) return
        recommendation.value = data
        error.value = null
        // First load: take the server's default budget (half the full restock cost)
        if (budget.value === null) budget.value = data.budget
      } catch (err) {
        if (thisRequest === requestId) error.value = 'Failed to load recommendations: ' + err.message
      } finally {
        if (thisRequest === requestId) loading.value = false
      }
    }

    // Debounce slider input so dragging doesn't send a request per pixel
    let debounceTimer = null
    watch(budget, (value, oldValue) => {
      if (oldValue === null) return
      placedOrder.value = null
      clearTimeout(debounceTimer)
      debounceTimer = setTimeout(() => loadRecommendations(value), 150)
    })

    // Only allow ordering what is on screen: the slider updates `budget` at once but the
    // recommendation arrives after the debounce + fetch, so block the button until they
    // match. Also block after a successful order (no accidental duplicate) and on errors.
    const canPlaceOrder = computed(() =>
      !!recommendation.value &&
      recommendation.value.recommended.length > 0 &&
      recommendation.value.budget === budget.value &&
      !loading.value && !error.value && !placing.value && !placedOrder.value
    )

    const placeOrder = async () => {
      if (!canPlaceOrder.value) return
      placing.value = true
      orderError.value = null
      try {
        // Send the budget the recommendation was computed for, not the live slider value
        placedOrder.value = await api.createRestockOrder(
          recommendation.value.budget,
          recommendation.value.recommended.map(i => i.item_sku)
        )
      } catch (err) {
        orderError.value = err.response?.data?.detail || err.message
      } finally {
        placing.value = false
      }
    }

    onMounted(() => loadRecommendations())

    return {
      t,
      translateProductName,
      loading,
      error,
      recommendation,
      budget,
      placing,
      canPlaceOrder,
      placedOrder,
      orderError,
      money,
      moneyExact,
      formatGrowth,
      totalItems,
      orderLeadTime,
      placeOrder
    }
  }
}
</script>

<style scoped>
.budget-card {
  margin-bottom: 1.5rem;
}

.budget-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 0.75rem;
}

.budget-label {
  font-size: 0.875rem;
  font-weight: 600;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.budget-value {
  font-size: 1.75rem;
  font-weight: 700;
  color: #0f172a;
}

.budget-slider {
  width: 100%;
  accent-color: #0f172a;
  cursor: pointer;
}

.budget-scale {
  display: flex;
  justify-content: space-between;
  font-size: 0.75rem;
  color: #64748b;
  margin-top: 0.25rem;
}

.stats-grid {
  grid-template-columns: repeat(4, 1fr);
}

@media (max-width: 800px) {
  .stats-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

.header-with-action {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.place-order-btn {
  background: #0f172a;
  color: #fff;
  border: none;
  border-radius: 6px;
  padding: 0.6rem 1.25rem;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
}

.place-order-btn:hover:not(:disabled) {
  background: #1e293b;
}

.place-order-btn:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.num {
  text-align: right;
}

.notice {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-radius: 8px;
  padding: 0.875rem 1.25rem;
  margin-bottom: 1.5rem;
  font-size: 0.875rem;
}

.success-notice {
  background: #f0fdf4;
  border: 1px solid #bbf7d0;
  color: #166534;
}

.error-notice {
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #991b1b;
}

.notice-link {
  color: #166534;
  font-weight: 600;
}

.skipped-card {
  margin-top: 1.5rem;
  opacity: 0.75;
}

.hint,
.empty {
  color: #64748b;
  font-size: 0.875rem;
  margin: 0 0 1rem;
}
</style>
