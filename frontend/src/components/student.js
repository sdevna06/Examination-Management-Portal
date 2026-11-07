import { toast, fail } from '../store.js';
import { get, post, qs } from '../api.js';
import { Modal, Badge, PageHead, Empty, t12, fdate } from './ui.js';
const { ref, reactive, onMounted, onBeforeUnmount } = Vue;
const common = { Modal, Badge, PageHead, Empty };

/* shared: exam detail + slot booking modal */
export const ExamDetail = {
  components: common,
  props: { id: Number },
  emits: ['close', 'changed'],
  setup(p, { emit }) {
    const d = ref(null);
    const load = async () => { try { d.value = await get('/api/student/exams/' + p.id); } catch (e) { fail(e); emit('close'); } };
    onMounted(load);
    const book = async (s) => {
      if (!confirm(`Book ${fdate(s.date)} at ${t12(s.start_time)} with ${s.examiner_name}?`)) return;
      try { await post('/api/student/book', { slot_id: s.id }); toast('Slot booked'); window.dispatchEvent(new Event('emp-refresh-bell')); emit('changed'); await load(); } catch (e) { fail(e); load(); }
    };
    return { d, book, t12, fdate };
  },
  template: `
  <Modal :title="d ? d.name : 'Examination'" wide @close="$emit('close')"><div v-if="d">
    <div class="mb-2"><Badge :s="d.status" /> <span class="text-secondary small ms-1">{{ d.course_code }} · {{ d.course_name }} · {{ d.exam_type }} · {{ d.duration }} min · {{ d.max_marks }} marks</span></div>
    <p v-if="d.instructions" class="mb-3"><b>Instructions:</b> {{ d.instructions }}</p>
    <div v-if="d.rubrics.length" class="mb-3"><b>How you are marked</b><ul class="mb-0"><li v-for="(r, i) in d.rubrics" :key="i">{{ r.criterion }} ({{ r.max_marks }})<span v-if="r.description" class="text-secondary"> - {{ r.description }}</span></li></ul></div>
    <div v-if="d.my_booking" class="alert alert-success py-2">You have a booking for this examination ({{ d.my_booking.status }}).</div>
    <b>Slots</b><Empty v-if="!d.slots.length" text="No slots published yet." />
    <div class="row g-2 mt-1"><div class="col-md-6" v-for="s in d.slots" :key="s.id"><div class="slot-chip" :class="{ full: s.available_seats < 1 }">
      <div class="fw-semibold">{{ fdate(s.date) }}, {{ t12(s.start_time) }} - {{ t12(s.end_time) }}</div>
      <div class="small text-secondary">{{ s.examiner_name }} · {{ s.available_seats }} of {{ s.capacity }} seats left<span v-if="s.location"> · {{ s.location }}</span></div>
      <button class="btn btn-sm btn-primary mt-2" v-if="d.status === 'Booking Open' && !d.my_booking" :disabled="s.available_seats < 1" @click="book(s)">{{ s.available_seats < 1 ? 'Full' : 'Book this slot' }}</button></div></div></div>
    <p v-if="d.status !== 'Booking Open' && !d.my_booking" class="text-secondary small mt-3">Booking is not open for this examination.</p>
  </div></Modal>`,
};

/* ------------------------------------------------------------ Dashboard */
export const StudentDashboard = {
  components: { ...common, ExamDetail },
  setup() {
    const d = ref(null), sel = ref(null);
    const load = async () => { try { d.value = await get('/api/student/dashboard'); } catch (e) { fail(e); } };
    onMounted(load);
    return { d, sel, load, t12, fdate };
  },
  template: `
  <div><PageHead title="Dashboard" sub="Your examinations, bookings and results" />
  <div v-if="d">
    <div class="row g-3 mb-4">
      <div class="col-6 col-lg-3"><div class="tile"><div class="score">{{ d.available_exams.length }}</div><div class="lbl">Open for booking</div></div></div>
      <div class="col-6 col-lg-3"><div class="tile"><div class="score">{{ d.available_slots }}</div><div class="lbl">Seats available</div></div></div>
      <div class="col-6 col-lg-3"><div class="tile"><div class="score">{{ d.upcoming.length }}</div><div class="lbl">Upcoming examinations</div></div></div>
      <div class="col-6 col-lg-3"><div class="tile"><div class="score">{{ d.results.length }}</div><div class="lbl">Published results</div></div></div></div>
    <div class="row g-3">
      <div class="col-lg-6"><div class="panel h-100"><h5>Upcoming</h5><Empty v-if="!d.upcoming.length" text="Nothing booked. Pick a slot from Examinations." />
        <div v-for="b in d.upcoming" :key="b.id" class="border-top py-2"><div class="fw-semibold">{{ b.exam_name }}</div>
          <div class="small text-secondary">{{ fdate(b.date) }}, {{ t12(b.start_time) }} · {{ b.examiner_name }}</div></div></div></div>
      <div class="col-lg-6"><div class="panel h-100"><h5>Open for booking</h5><Empty v-if="!d.available_exams.length" text="No examinations are open right now." />
        <div v-for="e in d.available_exams" :key="e.id" class="border-top py-2 d-flex justify-content-between align-items-center">
          <div><div class="fw-semibold">{{ e.name }}</div><div class="small text-secondary">{{ e.course_code }} · {{ e.seats }} seat(s) left</div></div>
          <button class="btn btn-sm btn-primary" @click="sel = e.id">View slots</button></div></div></div>
      <div class="col-12" v-if="d.results.length"><div class="panel"><h5>Latest results</h5>
        <div v-for="b in d.results" :key="b.id" class="border-top py-2 d-flex justify-content-between"><span>{{ b.exam_name }}</span><b>{{ b.total_marks }} / {{ b.max_marks }}</b></div></div></div>
    </div>
  </div>
  <ExamDetail v-if="sel" :id="sel" @close="sel = null; load()" @changed="load" /></div>`,
};

/* ------------------------------------------------------------ Exams */
export const StudentExams = {
  components: { ...common, ExamDetail },
  setup() {
    const list = ref([]), courses = ref([]), sel = ref(null), f = reactive({ q: '', exam_type: '', status: '', course_id: '' });
    const load = async () => { try { list.value = await get('/api/student/exams' + qs(f)); } catch (e) { fail(e); } };
    onMounted(async () => { load(); courses.value = await get('/api/student/courses'); });
    return { list, courses, sel, f, load, fdate };
  },
  template: `
  <div><PageHead title="Examinations" sub="Search, filter and book a slot" />
  <div class="panel mb-3"><div class="row g-2">
    <div class="col-md-4"><input class="form-control" placeholder="Search exam or course" v-model="f.q" @input="load" aria-label="Search"></div>
    <div class="col-md-3"><select class="form-select" v-model="f.course_id" @change="load" aria-label="Course"><option value="">All courses</option><option v-for="c in courses" :key="c.id" :value="c.id">{{ c.code }}</option></select></div>
    <div class="col-md-2"><select class="form-select" v-model="f.exam_type" @change="load" aria-label="Type"><option value="">Any type</option><option>Viva</option><option>Practical</option><option>Project Demo</option><option>Assessment</option></select></div>
    <div class="col-md-3"><select class="form-select" v-model="f.status" @change="load" aria-label="Status"><option value="">Any status</option><option>Slot Creation</option><option>Booking Open</option><option>Closed</option><option>Completed</option></select></div></div></div>
  <Empty v-if="!list.length" text="No examinations match. Try clearing the filters." />
  <div class="row g-3"><div class="col-lg-6" v-for="e in list" :key="e.id"><div class="panel h-100">
    <div class="d-flex justify-content-between"><h5 class="mb-1">{{ e.name }}</h5><Badge :s="e.status" /></div>
    <div class="small text-secondary mb-2">{{ e.course_code }} · {{ e.course_name }}</div>
    <div class="small mb-3">{{ e.exam_type }} · {{ e.duration }} min · {{ e.max_marks }} marks<br>Booking closes {{ fdate(e.booking_end) }} · {{ e.seats }} seat(s) open</div>
    <button class="btn btn-sm" :class="e.my_booking ? 'btn-outline-primary' : 'btn-primary'" @click="sel = e.id">{{ e.my_booking ? 'View my booking (' + e.my_booking + ')' : 'View slots' }}</button></div></div></div>
  <ExamDetail v-if="sel" :id="sel" @close="sel = null" @changed="load" /></div>`,
};

/* ------------------------------------------------------------ Bookings */
export const StudentBookings = {
  components: common,
  setup() {
    const list = ref([]), exporting = ref(false);
    let timer;
    const load = async () => { try { list.value = await get('/api/student/bookings'); } catch (e) { fail(e); } };
    onMounted(load);
    onBeforeUnmount(() => clearInterval(timer));
    const canCancel = (b) => b.status === 'Booked' && b.exam_status === 'Booking Open' && (!b.booking_end || new Date().toISOString().slice(0, 10) <= b.booking_end);
    const cancel = async (b) => {
      if (!confirm(`Cancel your booking for ${b.exam_name}?`)) return;
      try { await post(`/api/student/bookings/${b.id}/cancel`); toast('Booking cancelled'); window.dispatchEvent(new Event('emp-refresh-bell')); load(); } catch (e) { fail(e); }
    };
    const exportCsv = async () => {
      exporting.value = true;
      try {
        const { job_id } = await post('/api/student/export');
        toast('Export started. We will alert you when it is ready.', 'info');
        let tries = 0;
        timer = setInterval(async () => {
          tries++;
          try {
            const s = await get('/api/student/export/' + job_id);
            if (s.state === 'SUCCESS') {
              clearInterval(timer); exporting.value = false;
              toast('Your CSV export is ready. Downloading…');
              window.dispatchEvent(new Event('emp-refresh-bell'));
              location.href = '/api/student/export/download/' + s.file;
            } else if (s.state === 'FAILURE' || tries > 60) { clearInterval(timer); exporting.value = false; toast(s.error || 'Export took too long. Is the Celery worker running?', 'danger'); }
          } catch (e) { clearInterval(timer); exporting.value = false; fail(e); }
        }, 1500);
      } catch (e) { exporting.value = false; fail(e); }
    };
    return { list, exporting, canCancel, cancel, exportCsv, t12, fdate };
  },
  template: `
  <div><PageHead title="My bookings" sub="Booking status and examination history">
    <button class="btn btn-outline-primary" :disabled="exporting" @click="exportCsv">{{ exporting ? 'Preparing CSV…' : 'Export history as CSV' }}</button></PageHead>
  <div class="panel"><Empty v-if="!list.length" text="No bookings yet. Find an examination and book a slot." />
    <div class="table-responsive" v-else><table class="table align-middle"><thead><tr><th>Examination</th><th>When</th><th>Examiner</th><th>Status</th><th>Marks</th><th></th></tr></thead>
      <tbody><tr v-for="b in list" :key="b.id"><td><div class="fw-semibold">{{ b.exam_name }}</div><small class="text-secondary">{{ b.course_code }}</small></td>
        <td>{{ fdate(b.date) }}<br><small>{{ t12(b.start_time) }} - {{ t12(b.end_time) }}</small><div v-if="b.meeting_link" class="small"><a :href="b.meeting_link" target="_blank" rel="noopener">Meeting link</a></div></td>
        <td>{{ b.examiner_name }}</td><td><Badge :s="b.status" /></td>
        <td><span v-if="b.total_marks != null">{{ b.total_marks }} / {{ b.max_marks }}</span><span v-else class="text-secondary">-</span></td>
        <td class="text-end text-nowrap"><button v-if="canCancel(b)" class="btn btn-sm btn-outline-danger" @click="cancel(b)">Cancel</button>
          <a v-if="b.total_marks != null" class="btn btn-sm btn-outline-primary" :href="'/api/student/scorecard/' + b.id">Scorecard</a></td></tr></tbody></table></div></div></div>`,
};

/* ------------------------------------------------------------ Results */
export const StudentResults = {
  components: common,
  setup() {
    const list = ref([]);
    onMounted(async () => { try { list.value = await get('/api/student/results'); } catch (e) { fail(e); } });
    return { list, fdate };
  },
  template: `
  <div><PageHead title="Results" sub="Published marks and examiner feedback" />
  <Empty v-if="!list.length" text="No results published yet. You will get an alert and an email when they are." />
  <div class="row g-3"><div class="col-lg-6" v-for="b in list" :key="b.id"><div class="panel h-100">
    <div class="d-flex justify-content-between align-items-start"><div><h5 class="mb-0">{{ b.exam_name }}</h5><div class="small text-secondary">{{ b.course_code }} · {{ fdate(b.date) }} · {{ b.examiner_name }}</div></div>
      <div class="score fs-2 text-nowrap">{{ b.total_marks }}<small class="text-secondary fs-6"> / {{ b.max_marks }}</small></div></div>
    <p class="mt-3 mb-2"><b>Examiner feedback</b><br>{{ b.remarks || 'No remarks provided.' }}</p>
    <a class="btn btn-sm btn-outline-primary" :href="'/api/student/scorecard/' + b.id">Download scorecard</a></div></div></div></div>`,
};
