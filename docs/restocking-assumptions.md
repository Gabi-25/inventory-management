# Restocking tab: invented data and assumptions

The Restocking tab recommends what to restock within a budget, based on the 30-day demand
forecast. The source data was missing several things the feature needs, so the values and
rules below were **invented or decided during the workshop** (10 Dec 2026). Review them
before treating any number on the tab as real.

## Invented data

The demand forecast (`server/data/demand_forecasts.json`) had no prices and no lead times.
Only PSU-501 also exists in `inventory.json`; the other 8 forecast SKUs don't appear in
inventory or in any order. So `unit_cost` and `lead_time_days` were added by hand:

| SKU | Item | Forecast units (30 d) | Unit cost | Lead time | Source of the cost |
|---|---|---|---|---|---|
| WDG-001 | Industrial Widget Type A | 450 | $12.50 | 10 d | invented |
| BRG-102 | Steel Bearing Assembly | 152 | $45.00 | 14 d | invented |
| GSK-203 | High-Temperature Gasket | 600 | $8.75 | 7 d | invented |
| MTR-304 | Electric Motor 5HP | 35 | $420.00 | 30 d | invented |
| FLT-405 | Oil Filter Cartridge | 950 | $6.20 | 5 d | invented |
| VLV-506 | Pressure Relief Valve | 121 | $85.00 | 21 d | invented |
| PSU-501 | 5V 10A Switching Power Supply | 252 | $18.99 | 12 d | real (`inventory.json`) |
| SNR-420 | Temperature Sensor Module | 182 | $32.00 | 14 d | invented |
| CTL-330 | Logic Controller Board | 96 | $145.00 | 25 d | invented |

**All lead times are invented**, including PSU-501's. Restocking every item fully costs
**$73,119.48**.

## Business rules decided

| Topic | Decision | Alternatives rejected |
|---|---|---|
| What to restock | The 9 demand-forecast items | Inventory items below reorder point |
| Quantity per item | The full `forecasted_demand` for the next 30 days | Forecast minus stock on hand (forecast SKUs have no stock data) |
| Ranking | Trend first (increasing, then stable, then decreasing), then demand growth % | Value, lead time |
| Fitting the budget | **Whole items only**. Walk the ranking; an item that doesn't fit is skipped, and cheaper items further down can still fill the gap | Partial quantities; proportional split |
| Slider range | $0 to full restock cost rounded up to $500 ($73,500), step $500, default half ($36,500) | Fixed $0-50,000 |
| Order lead time | The order ships as one delivery: lead time = slowest item; expected delivery = submitted date + lead time | Per-line deliveries |
| Order total | Recomputed on the server from SKUs; rejected if over budget | Trusting client prices |
| Storage | In memory on the backend (`restock_orders` in `main.py`), **lost on server restart** | Browser localStorage; JSON file |
| Orders tab | "Submitted Orders" section kept separate from the 250 customer orders; not filtered and not counted in status cards or dashboard KPIs | Merging into `orders` |
| Currency | Amounts stored in USD; shown in JPY (x150, `utils/currency.js`) when the locale is Japanese | |

## Known simplifications (candidates for later)

- Current stock isn't considered: we buy the whole forecast even if the warehouse already holds some.
- No supplier, warehouse or approval step on the order. No cancel or edit.
- Order numbers (`RST-0001`, ...) restart when the server restarts.
- The user can't untick or adjust individual items; the recommendation is all or nothing per budget.

## Where it lives

- Backend: `server/main.py` (section "Restocking"), data in `server/data/demand_forecasts.json`
- Frontend: `client/src/views/Restocking.vue`, Submitted Orders section in `client/src/views/Orders.vue`, calls in `client/src/api.js`, texts in `client/src/locales/{en,ja}.js`
- Tests: `tests/backend/test_restocking.py`
