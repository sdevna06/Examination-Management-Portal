const { ref, onMounted, onBeforeUnmount, watch } = Vue;

export const Modal = {
  props: { title: String, wide: Boolean },
  emits: ['close'],
  template: `
  <div class="modal d-block emp-modal" tabindex="-1" role="dialog" aria-modal="true" @mousedown.self="$emit('close')" @keydown.esc="$emit('close')">
    <div class="modal-dialog modal-dialog-scrollable modal-dialog-centered" :class="wide ? 'modal-lg' : ''">
      <div class="modal-content">
        <div class="modal-header"><h5 class="modal-title">{{ title }}</h5>
          <button type="button" class="btn-close" aria-label="Close" @click="$emit('close')"></button></div>
        <div class="modal-body"><slot /></div>
        <div class="modal-footer" v-if="$slots.footer"><slot name="footer" /></div>
      </div>
    </div>
  </div>`,
};

const COLORS = {
  Draft: 'secondary', 'Slot Creation': 'info', 'Booking Open': 'success', Closed: 'warning', Completed: 'dark',
  Available: 'success', Full: 'danger', Cancelled: 'secondary', Booked: 'primary', Active: 'success', Inactive: 'secondary',
  Submitted: 'success', Pending: 'warning',
};
export const Badge = {
  props: { s: String },
  template: `<span class="badge" :class="'text-bg-' + (map[s] || 'light')">{{ s }}</span>`,
  data: () => ({ map: COLORS }),
};

export const ChartBox = {
  props: { type: { type: String, default: 'bar' }, items: Array, label: String },
  setup(p) {
    const el = ref(null);
    let chart;
    const draw = () => {
      if (!el.value) return;
      if (chart) chart.destroy();
      chart = new Chart(el.value, {
        type: p.type,
        data: { labels: p.items.map((i) => i.label), datasets: [{ label: p.label, data: p.items.map((i) => i.value),
          backgroundColor: '#2B4C7E', borderColor: '#2B4C7E', tension: 0.3 }] },
        options: { maintainAspectRatio: false, plugins: { legend: { display: false } },
          scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } },
      });
    };
    onMounted(draw);
    watch(() => p.items, draw);
    onBeforeUnmount(() => chart && chart.destroy());
    return { el };
  },
  template: `<div style="height:230px"><canvas ref="el"></canvas></div>`,
};

export const MultiChart = {
  props: { type: { type: String, default: 'bar' }, labels: Array, datasets: Array, stacked: Boolean },
  setup(p) {
    const el = ref(null);
    let chart;
    const draw = () => {
      if (!el.value) return;
      if (chart) chart.destroy();
      chart = new Chart(el.value, {
        type: p.type,
        data: { labels: p.labels, datasets: p.datasets.map((d) => ({ tension: 0.3, ...d })) },
        options: { maintainAspectRatio: false, plugins: { legend: { display: p.datasets.length > 1 } },
          scales: { x: { stacked: p.stacked }, y: { stacked: p.stacked, beginAtZero: true, ticks: { precision: 0 } } } },
      });
    };
    onMounted(draw);
    watch(() => [p.labels, p.datasets], draw);
    onBeforeUnmount(() => chart && chart.destroy());
    return { el };
  },
  template: `<div style="height:230px"><canvas ref="el"></canvas></div>`,
};

export const PageHead = {
  props: { title: String, sub: String },
  template: `<div class="page-head"><div><h2>{{ title }}</h2><p v-if="sub">{{ sub }}</p></div><div><slot /></div></div>`,
};

export const Empty = { props: { text: String }, template: `<div class="empty">{{ text }}</div>` };

export const t12 = (t) => {
  if (!t) return '';
  const [h, m] = t.split(':').map(Number);
  return `${((h + 11) % 12) + 1}:${String(m).padStart(2, '0')} ${h < 12 ? 'AM' : 'PM'}`;
};
export const fdate = (d) => (d ? new Date(d + 'T00:00:00').toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : '-');
