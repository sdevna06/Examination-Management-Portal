import { get, post } from '../api.js';
import { Modal, Empty } from './ui.js';
const { ref, onMounted } = Vue;

export default {
  components: { Modal, Empty },
  emits: ['close'],
  setup() {
    const items = ref([]);
    onMounted(async () => { items.value = await get('/api/student/notifications'); await post('/api/student/notifications/read'); });
    return { items };
  },
  template: `
  <Modal title="Alerts" @close="$emit('close')">
    <Empty v-if="!items.length" text="No alerts yet. Bookings, reminders and results will show up here." />
    <ul class="list-group list-group-flush">
      <li v-for="n in items" :key="n.id" class="list-group-item px-0">
        <div :class="{ 'fw-semibold': !n.is_read }">{{ n.message }}</div>
        <small class="text-secondary">{{ n.created_at }}</small>
      </li>
    </ul>
  </Modal>`,
};
