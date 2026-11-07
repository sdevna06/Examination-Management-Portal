import { toast, fail } from '../store.js';
import { get, post, put, del } from '../api.js';
import { Modal, Badge, PageHead, Empty, t12, fdate } from './ui.js';
const { ref, reactive, computed, onMounted } = Vue;
const common = { Modal, Badge, PageHead, Empty };

/* ------------------------------------------------------------ Dashboard */
export const ExaminerDashboard = {
  components: common,
  setup() {
    const d = ref(null);
    onMounted(async () => { try { d.value = await get('/api/examiner/dashboard'); } catch (e) { fail(e); } });
    return { d, t12, fdate };
  },
  template: `
  <div><PageHead title="Dashboard" sub="Your examinations, slots and marking at a glance" />
  <div v-if="d">
    <div class="row g-3 mb-4">
      <div class="col-6 col-lg-3"><div class="tile"><div class="score">{{ d.assigned_exams }}</div><div class="lbl">Assigned examinations</div></div></div>
      <div class="col-6 col-lg-3"><div class="tile"><div class="score">{{ d.slots }}</div><div class="lbl">Slots created</div></div></div>
      <div class="col-6 col-lg-3"><div class="tile"><div class="score">{{ d.booked_students }}</div><div class="lbl">Students booked</div></div></div>
      <div class="col-6 col-lg-3"><div class="tile pen"><div class="score">{{ d.pending_evaluations }}</div><div class="lbl">Pending evaluations</div></div></div>
    </div>
    <div class="panel"><h5>Upcoming slots</h5><Empty v-if="!d.upcoming.length" text="No upcoming slots. Create slots under My slots." />
      <div v-for="(s, i) in d.upcoming" :key="i" class="d-flex justify-content-between border-top py-2"><span>{{ s.exam_name }}</span>
        <span>{{ fdate(s.date) }}, {{ t12(s.start_time) }} · {{ s.booked }} booked</span></div></div>
  </div></div>`,
};

/* ------------------------------------------------------------ Assigned exams */
export const ExaminerExams = {
  components: common,
  setup() {
    const list = ref([]), rub = ref(null), rubs = ref([]);
    const load = async () => { try { list.value = await get('/api/examiner/exams'); } catch (e) { fail(e); } };
    onMounted(load);
    const complete = async (e) => {
      if (!confirm(`Mark ${e.name} as completed? Your slots will be closed.`)) return;
      try { const r = await post(`/api/examiner/exams/${e.id}/complete`); toast('Marked as completed. Exam status: ' + r.exam_status); load(); } catch (x) { fail(x); }
    };
    const showRubric = async (e) => { rub.value = e; rubs.value = await get(`/api/examiner/exams/${e.id}/rubrics`); };
    return { list, rub, rubs, complete, showRubric, fdate };
  },
  template: `
  <div><PageHead title="My examinations" sub="Examinations assigned to you by the admin" />
  <Empty v-if="!list.length" text="Nothing assigned yet. The admin assigns examiners when creating an examination." />
  <div class="row g-3"><div class="col-lg-6" v-for="e in list" :key="e.id"><div class="panel h-100">
    <div class="d-flex justify-content-between"><h5 class="mb-1">{{ e.name }}</h5><Badge :s="e.status" /></div>
    <div class="text-secondary small mb-2">{{ e.course_code }} · {{ e.exam_type }} · {{ e.duration }} min · {{ e.max_marks }} marks</div>
    <div class="small mb-3">Booking {{ fdate(e.booking_start) }} to {{ fdate(e.booking_end) }}<br>
      Your slots: <b>{{ e.my_slots }}</b> · Students: <b>{{ e.my_students }}</b> · <span :class="{ 'pen-note': e.my_pending }">Pending evaluations: {{ e.my_pending }}</span></div>
    <button class="btn btn-sm btn-outline-primary me-2" @click="showRubric(e)">View rubric</button>
    <button v-if="['Booking Open','Closed'].includes(e.status)" class="btn btn-sm btn-primary" @click="complete(e)">Mark completed</button>
  </div></div></div>
  <Modal v-if="rub" :title="'Rubric · ' + rub.name" @close="rub = null"><Empty v-if="!rubs.length" text="No rubric yet." />
    <table v-else class="table"><thead><tr><th>Criterion</th><th>Max</th><th>Weight</th></tr></thead><tbody><tr v-for="r in rubs" :key="r.id"><td>{{ r.criterion }}<div class="small text-secondary">{{ r.description }}</div></td><td>{{ r.max_marks }}</td><td>{{ r.weightage }}</td></tr></tbody></table></Modal></div>`,
};

/* ------------------------------------------------------------ Slots */
export const ExaminerSlots = {
  components: common,
  setup() {
    const slots = ref([]), exams = ref([]), form = ref(null), students = ref(null), slotFor = ref(null);
    const load = async () => { try { slots.value = await get('/api/examiner/slots'); } catch (e) { fail(e); } };
    onMounted(async () => { load(); exams.value = await get('/api/examiner/exams'); });
    const open = computed(() => exams.value.filter((e) => e.status === 'Slot Creation'));
    const blank = () => ({ exam_id: open.value[0]?.id || '', date: '', start_time: '', end_time: '', capacity: 1, meeting_link: '', location: '' });
    const today = new Date().toISOString().slice(0, 10);
    const canEdit = (s) => ['Slot Creation', 'Draft'].includes(s.exam_status) && s.booked === 0;
    const save = async () => {
      try {
        form.value.id ? await put('/api/examiner/slots/' + form.value.id, form.value) : await post('/api/examiner/slots', form.value);
        toast('Slot saved'); form.value = null; load();
      } catch (e) { fail(e); }
    };
    const remove = async (s) => { if (!confirm('Remove this slot?')) return; try { await del('/api/examiner/slots/' + s.id); toast('Slot removed'); load(); } catch (e) { fail(e); } };
    const showStudents = async (s) => { slotFor.value = s; students.value = await get(`/api/examiner/slots/${s.id}/students`); };
    return { slots, exams, open, form, blank, today, canEdit, save, remove, students, slotFor, showStudents, t12, fdate };
  },
  template: `
  <div><PageHead title="My slots" sub="Create availability while slot creation is open for an examination">
    <button class="btn btn-primary" :disabled="!open.length" @click="form = blank()">Create slot</button></PageHead>
  <p v-if="!open.length" class="text-secondary">Slot creation is not open for any of your examinations right now.</p>
  <div class="panel"><Empty v-if="!slots.length" text="No slots yet." />
    <div class="table-responsive" v-else><table class="table align-middle"><thead><tr><th>Examination</th><th>When</th><th>Seats</th><th>Venue / link</th><th>Status</th><th></th></tr></thead>
      <tbody><tr v-for="s in slots" :key="s.id"><td>{{ s.exam_name }}</td><td>{{ fdate(s.date) }}<br><small>{{ t12(s.start_time) }} - {{ t12(s.end_time) }}</small></td>
        <td>{{ s.booked }} / {{ s.capacity }}</td><td class="small"><a v-if="s.meeting_link" :href="s.meeting_link" target="_blank" rel="noopener">Meeting link</a><span v-else>{{ s.location || '-' }}</span></td>
        <td><Badge :s="s.status" /></td><td class="text-end text-nowrap">
          <button class="btn btn-sm btn-outline-secondary me-1" @click="showStudents(s)">Students</button>
          <template v-if="canEdit(s)"><button class="btn btn-sm btn-outline-primary me-1" @click="form = { ...s }">Edit</button><button class="btn btn-sm btn-outline-danger" @click="remove(s)">Remove</button></template></td></tr></tbody></table></div></div>

  <Modal v-if="form" :title="form.id ? 'Edit slot' : 'Create slot'" @close="form = null"><form id="sf" @submit.prevent="save">
    <div class="mb-3" v-if="!form.id"><label class="form-label">Examination</label><select class="form-select" v-model="form.exam_id" required><option v-for="e in open" :key="e.id" :value="e.id">{{ e.name }} ({{ e.duration }} min)</option></select></div>
    <div class="mb-3"><label class="form-label">Date</label><input type="date" class="form-control" v-model="form.date" :min="today" required></div>
    <div class="row"><div class="col-6 mb-3"><label class="form-label">Start time</label><input type="time" class="form-control" v-model="form.start_time" required></div>
      <div class="col-6 mb-3"><label class="form-label">End time</label><input type="time" class="form-control" v-model="form.end_time" required></div></div>
    <div class="mb-3"><label class="form-label">Maximum students</label><input type="number" min="1" max="500" class="form-control" v-model="form.capacity" required></div>
    <div class="mb-3"><label class="form-label">Meeting link (optional)</label><input type="url" class="form-control" v-model="form.meeting_link" placeholder="https://meet.google.com/…"></div>
    <div class="mb-3"><label class="form-label">Room / location (optional)</label><input class="form-control" v-model="form.location" maxlength="150"></div></form>
    <template #footer><button class="btn btn-primary" form="sf">Save slot</button></template></Modal>
  <Modal v-if="students" title="Booked students" @close="students = null; slotFor = null"><Empty v-if="!students.length" text="No students booked yet." />
    <table v-else class="table"><thead><tr><th>Student</th><th>ID</th><th>Marks</th></tr></thead><tbody><tr v-for="s in students" :key="s.booking_id"><td>{{ s.name }}<br><small class="text-secondary">{{ s.email }}</small></td><td>{{ s.enrollment_no }}</td><td>{{ s.total_marks != null ? s.total_marks : 'Not evaluated' }}</td></tr></tbody></table></Modal></div>`,
};

/* ------------------------------------------------------------ Evaluate */
export const ExaminerEvaluate = {
  components: common,
  setup() {
    const list = ref([]), ev = ref(null), scores = reactive({}), remarks = ref('');
    const load = async () => { try { list.value = await get('/api/examiner/evaluations'); } catch (e) { fail(e); } };
    onMounted(load);
    const open = async (b) => {
      try {
        const d = await get(`/api/examiner/bookings/${b.booking_id}/evaluation`);
        Object.keys(scores).forEach((k) => delete scores[k]);
        d.rubrics.forEach((r) => { scores[r.id] = d.scores[r.id] ?? ''; });
        remarks.value = d.evaluation?.remarks || '';
        ev.value = { ...d, row: b };
      } catch (e) { fail(e); }
    };
    const submit = async () => {
      try {
        const r = await post(`/api/examiner/bookings/${ev.value.row.booking_id}/evaluate`, { scores: { ...scores }, remarks: remarks.value });
        toast(`Saved. Total ${r.total_marks} / ${ev.value.booking.max_marks}`); ev.value = null; load();
      } catch (e) { fail(e); }
    };
    return { list, ev, scores, remarks, open, submit, fdate, t12 };
  },
  template: `
  <div><PageHead title="Evaluations" sub="Score students against the rubric. Pending ones come first." />
  <div class="panel"><Empty v-if="!list.length" text="No students have booked your slots yet." />
    <div class="table-responsive" v-else><table class="table align-middle"><thead><tr><th>Student</th><th>Examination</th><th>When</th><th>Marks</th><th></th></tr></thead>
      <tbody><tr v-for="b in list" :key="b.booking_id"><td>{{ b.student_name }}<br><small class="text-secondary">{{ b.enrollment_no }}</small></td><td>{{ b.exam_name }}</td>
        <td>{{ fdate(b.date) }} {{ t12(b.start_time) }}</td>
        <td><span v-if="b.evaluation_id">{{ b.total_marks }} / {{ b.max_marks }}</span><span v-else class="pen-note">Pending</span></td>
        <td class="text-end"><button class="btn btn-sm" :class="b.evaluation_id ? 'btn-outline-primary' : 'btn-primary'" :disabled="b.results_published == 1" @click="open(b)">{{ b.evaluation_id ? 'Edit marks' : 'Evaluate' }}</button></td></tr></tbody></table></div></div>
  <Modal v-if="ev" :title="'Evaluate · ' + ev.booking.student_name" wide @close="ev = null"><form id="evf" @submit.prevent="submit">
    <p class="small text-secondary">{{ ev.booking.exam_name }} · maximum {{ ev.booking.max_marks }} marks</p>
    <Empty v-if="!ev.rubrics.length" text="This examination has no rubric yet. Ask the admin to add criteria." />
    <div v-for="r in ev.rubrics" :key="r.id" class="row align-items-center border-top py-2">
      <div class="col-md-8"><label class="fw-semibold" :for="'r' + r.id">{{ r.criterion }}</label><div class="small text-secondary">{{ r.description }} (weight {{ r.weightage }})</div></div>
      <div class="col-md-4"><div class="input-group"><input :id="'r' + r.id" type="number" step="0.5" min="0" :max="r.max_marks" class="form-control" v-model="scores[r.id]" required><span class="input-group-text">/ {{ r.max_marks }}</span></div></div></div>
    <div class="mt-3"><label class="form-label" for="rem">Remarks for the student</label><textarea id="rem" class="form-control" rows="3" v-model="remarks" maxlength="2000"></textarea></div></form>
    <template #footer><button class="btn btn-primary" form="evf" :disabled="!ev.rubrics.length">Submit marks</button></template></Modal></div>`,
};
