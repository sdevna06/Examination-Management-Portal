import { toast, fail } from '../store.js';
import { get, post, put, del, qs } from '../api.js';
import { Modal, Badge, ChartBox, MultiChart, PageHead, Empty, t12, fdate } from './ui.js';
const { ref, reactive, computed, onMounted } = Vue;

const common = { Modal, Badge, ChartBox, MultiChart, PageHead, Empty };

/* ------------------------------------------------------------ Dashboard */
export const AdminDashboard = {
  components: common,
  setup() {
    const d = ref(null);
    onMounted(async () => { try { d.value = await get('/api/admin/stats'); } catch (e) { fail(e); } });
    const tiles = computed(() => d.value ? [['Courses', d.value.totals.courses], ['Examinations', d.value.totals.exams],
      ['Students', d.value.totals.students], ['Examiners', d.value.totals.examiners], ['Slots', d.value.totals.slots], ['Bookings', d.value.totals.bookings]] : []);
    return { d, tiles };
  },
  template: `
  <div><PageHead title="Dashboard" sub="Everything happening across the portal" />
  <div v-if="d">
    <div class="row g-3 mb-4"><div class="col-6 col-lg-2" v-for="t in tiles" :key="t[0]">
      <div class="tile"><div class="score">{{ t[1] }}</div><div class="lbl">{{ t[0] }}</div></div></div></div>
    <div class="row g-3">
      <div class="col-lg-6"><div class="panel"><h5>Popular examinations</h5><ChartBox :items="d.charts.popular_exams" label="Bookings" /></div></div>
      <div class="col-lg-6"><div class="panel"><h5>Examiner workload</h5><ChartBox :items="d.charts.examiner_workload" label="Students" /></div></div>
      <div class="col-12"><div class="panel"><h5>Booking trend (last 14 days with bookings)</h5><ChartBox type="line" :items="d.charts.booking_trend" label="Bookings" /></div></div>
    </div>
  </div></div>`,
};

/* ------------------------------------------------------------ Courses */
export const AdminCourses = {
  components: common,
  setup() {
    const list = ref([]), q = ref(''), form = ref(null);
    const load = async () => { try { list.value = await get('/api/admin/courses' + qs({ q: q.value })); } catch (e) { fail(e); } };
    const edit = (c) => { form.value = c ? { ...c } : { code: '', name: '', description: '', credits: 3, status: 'Active' }; };
    const save = async () => {
      try {
        form.value.id ? await put('/api/admin/courses/' + form.value.id, form.value) : await post('/api/admin/courses', form.value);
        toast('Course saved'); form.value = null; load();
      } catch (e) { fail(e); }
    };
    const remove = async (c) => {
      if (!confirm(`Delete course ${c.code}?`)) return;
      try { await del('/api/admin/courses/' + c.id); toast('Course deleted'); load(); } catch (e) { fail(e); }
    };
    onMounted(load);
    return { list, q, form, load, edit, save, remove };
  },
  template: `
  <div><PageHead title="Courses" sub="Courses hold one or more examinations">
    <button class="btn btn-primary" @click="edit()">Add course</button></PageHead>
  <div class="panel">
    <input class="form-control mb-3" style="max-width:320px" placeholder="Search by code, name or ID" v-model="q" @input="load" aria-label="Search courses">
    <Empty v-if="!list.length" text="No courses yet. Add one to start creating examinations." />
    <div class="table-responsive" v-else><table class="table align-middle">
      <thead><tr><th>Code</th><th>Name</th><th>Credits</th><th>Exams</th><th>Status</th><th></th></tr></thead>
      <tbody><tr v-for="c in list" :key="c.id"><td class="fw-semibold">{{ c.code }}</td><td>{{ c.name }}</td><td>{{ c.credits }}</td><td>{{ c.exam_count }}</td>
        <td><Badge :s="c.status" /></td>
        <td class="text-end text-nowrap"><button class="btn btn-sm btn-outline-primary me-1" @click="edit(c)">Edit</button>
        <button class="btn btn-sm btn-outline-danger" @click="remove(c)">Delete</button></td></tr></tbody></table></div>
  </div>
  <Modal v-if="form" :title="form.id ? 'Edit course' : 'Add course'" @close="form = null">
    <form @submit.prevent="save" id="cf">
      <div class="row"><div class="col-4 mb-3"><label class="form-label">Code</label><input class="form-control" v-model="form.code" required maxlength="20"></div>
      <div class="col-8 mb-3"><label class="form-label">Name</label><input class="form-control" v-model="form.name" required maxlength="120"></div></div>
      <div class="mb-3"><label class="form-label">Description</label><textarea class="form-control" rows="3" v-model="form.description" maxlength="1000"></textarea></div>
      <div class="row"><div class="col-6 mb-3"><label class="form-label">Credits</label><input type="number" min="0" max="30" class="form-control" v-model="form.credits"></div>
      <div class="col-6 mb-3"><label class="form-label">Status</label><select class="form-select" v-model="form.status"><option>Active</option><option>Inactive</option></select></div></div>
    </form>
    <template #footer><button class="btn btn-primary" form="cf">Save course</button></template>
  </Modal></div>`,
};

/* ------------------------------------------------------------ Exams */
const ACTIONS = {
  Draft: [['Slot Creation', 'Open slot creation']],
  'Slot Creation': [['Booking Open', 'Open student booking'], ['Closed', 'Close slot creation']],
  'Booking Open': [['Closed', 'Close booking'], ['Slot Creation', 'Back to slot creation']],
  Closed: [['Booking Open', 'Reopen booking'], ['Slot Creation', 'Reopen slot creation']],
  Completed: [],
};

export const AdminExams = {
  components: common,
  setup() {
    const list = ref([]), courses = ref([]), examiners = ref([]);
    const f = reactive({ q: '', status: '', exam_type: '' });
    const form = ref(null), rub = ref(null), rubs = ref([]), rf = ref(null);
    const load = async () => { try { list.value = await get('/api/admin/exams' + qs(f)); } catch (e) { fail(e); } };
    onMounted(async () => {
      load();
      courses.value = (await get('/api/admin/courses')).filter((c) => c.status === 'Active');
      examiners.value = (await get('/api/admin/examiners')).filter((x) => x.status === 'Active');
    });
    const edit = async (e) => {
      if (e) {
        const d = await get('/api/admin/exams/' + e.id);
        form.value = { ...d, examiner_ids: d.examiners.map((x) => x.id) };
      } else {
        form.value = { course_id: '', name: '', exam_type: 'Viva', duration: 15, max_marks: 20, instructions: '', slot_create_start: '', slot_create_end: '',
          booking_start: '', booking_end: '', examiner_ids: [] };
      }
    };
    const save = async () => {
      try {
        form.value.id ? await put('/api/admin/exams/' + form.value.id, form.value) : await post('/api/admin/exams', form.value);
        toast('Examination saved'); form.value = null; load();
      } catch (e) { fail(e); }
    };
    const setStatus = async (e, s) => { try { await post(`/api/admin/exams/${e.id}/status`, { status: s }); toast('Status changed to ' + s); load(); } catch (x) { fail(x); } };
    const publish = async (e) => {
      if (!confirm(`Publish results for ${e.name}? Students will be notified.`)) return;
      try { const r = await post(`/api/admin/exams/${e.id}/publish`); toast(`Results published, ${r.notified} student(s) notified`); load(); } catch (x) { fail(x); }
    };
    const remove = async (e) => { if (!confirm(`Delete ${e.name}?`)) return; try { await del('/api/admin/exams/' + e.id); toast('Examination deleted'); load(); } catch (x) { fail(x); } };
    const openRubric = async (e) => { rub.value = e; rf.value = null; rubs.value = await get(`/api/admin/exams/${e.id}/rubrics`); };
    const newCrit = () => { rf.value = { criterion: '', max_marks: '', weightage: 1, description: '' }; };
    const saveCrit = async () => {
      try {
        rf.value.id ? await put('/api/admin/rubrics/' + rf.value.id, rf.value) : await post(`/api/admin/exams/${rub.value.id}/rubrics`, rf.value);
        rf.value = null; rubs.value = await get(`/api/admin/exams/${rub.value.id}/rubrics`);
      } catch (e) { fail(e); }
    };
    const delCrit = async (r) => { try { await del('/api/admin/rubrics/' + r.id); rubs.value = await get(`/api/admin/exams/${rub.value.id}/rubrics`); } catch (e) { fail(e); } };
    const rubTotal = computed(() => rubs.value.reduce((a, r) => a + r.max_marks, 0));
    return { list, courses, examiners, f, form, rub, rubs, rf, load, edit, save, setStatus, publish, remove, openRubric, newCrit, saveCrit, delCrit, rubTotal, ACTIONS, fdate };
  },
  template: `
  <div><PageHead title="Examinations" sub="Create exams, configure timelines, rubrics and open or close each stage">
    <button class="btn btn-primary" @click="edit()">Create examination</button></PageHead>
  <div class="panel">
    <div class="row g-2 mb-3">
      <div class="col-md-5"><input class="form-control" placeholder="Search exam or course" v-model="f.q" @input="load" aria-label="Search"></div>
      <div class="col-md-3"><select class="form-select" v-model="f.status" @change="load" aria-label="Status"><option value="">Any status</option><option>Draft</option><option>Slot Creation</option><option>Booking Open</option><option>Closed</option><option>Completed</option></select></div>
      <div class="col-md-3"><select class="form-select" v-model="f.exam_type" @change="load" aria-label="Type"><option value="">Any type</option><option>Viva</option><option>Practical</option><option>Project Demo</option><option>Assessment</option></select></div>
    </div>
    <Empty v-if="!list.length" text="No examinations found. Create one after adding a course and examiners." />
    <div class="table-responsive" v-else><table class="table align-middle">
      <thead><tr><th>Examination</th><th>Type</th><th>Marks</th><th>Slots / bookings</th><th>Status</th><th>Actions</th></tr></thead>
      <tbody><tr v-for="e in list" :key="e.id">
        <td><div class="fw-semibold">{{ e.name }}</div><small class="text-secondary">{{ e.course_code }} · booking {{ fdate(e.booking_start) }} to {{ fdate(e.booking_end) }}</small></td>
        <td>{{ e.exam_type }}<br><small class="text-secondary">{{ e.duration }} min</small></td><td>{{ e.max_marks }}</td>
        <td>{{ e.slot_count }} / {{ e.booking_count }}</td>
        <td><Badge :s="e.status" /><div v-if="e.results_published" class="small text-success">Results published</div></td>
        <td><div class="d-flex flex-wrap gap-1">
          <button v-for="a in ACTIONS[e.status]" :key="a[0]" class="btn btn-sm btn-primary" @click="setStatus(e, a[0])">{{ a[1] }}</button>
          <button v-if="!e.results_published && ['Booking Open','Closed','Completed'].includes(e.status)" class="btn btn-sm btn-outline-success" @click="publish(e)">Publish results</button>
          <button class="btn btn-sm btn-outline-primary" @click="openRubric(e)">Rubric</button>
          <button class="btn btn-sm btn-outline-primary" @click="edit(e)">Edit</button>
          <button class="btn btn-sm btn-outline-danger" @click="remove(e)">Delete</button></div></td>
      </tr></tbody></table></div>
  </div>

  <Modal v-if="form" :title="form.id ? 'Edit examination' : 'Create examination'" wide @close="form = null">
    <form id="ef" @submit.prevent="save">
      <div class="row">
        <div class="col-md-6 mb-3"><label class="form-label">Course</label><select class="form-select" v-model="form.course_id" required>
          <option value="" disabled>Choose a course</option><option v-for="c in courses" :key="c.id" :value="c.id">{{ c.code }} · {{ c.name }}</option></select></div>
        <div class="col-md-6 mb-3"><label class="form-label">Examination name</label><input class="form-control" v-model="form.name" required maxlength="150"></div>
        <div class="col-md-4 mb-3"><label class="form-label">Type</label><select class="form-select" v-model="form.exam_type"><option>Viva</option><option>Practical</option><option>Project Demo</option><option>Assessment</option></select></div>
        <div class="col-md-4 mb-3"><label class="form-label">Duration (minutes)</label><input type="number" min="5" max="600" class="form-control" v-model="form.duration" required></div>
        <div class="col-md-4 mb-3"><label class="form-label">Maximum marks</label><input type="number" min="1" max="1000" class="form-control" v-model="form.max_marks" required></div>
      </div>
      <div class="row">
        <div class="col-6 col-md-3 mb-3"><label class="form-label">Slot creation starts</label><input type="date" class="form-control" v-model="form.slot_create_start"></div>
        <div class="col-6 col-md-3 mb-3"><label class="form-label">Slot creation ends</label><input type="date" class="form-control" v-model="form.slot_create_end" :min="form.slot_create_start"></div>
        <div class="col-6 col-md-3 mb-3"><label class="form-label">Booking starts</label><input type="date" class="form-control" v-model="form.booking_start"></div>
        <div class="col-6 col-md-3 mb-3"><label class="form-label">Booking ends (cancel deadline)</label><input type="date" class="form-control" v-model="form.booking_end" :min="form.booking_start"></div>
      </div>
      <div class="mb-3"><label class="form-label">Instructions for students</label><textarea class="form-control" rows="2" v-model="form.instructions" maxlength="2000"></textarea></div>
      <div class="mb-2"><label class="form-label">Assigned examiners</label>
        <div v-if="!examiners.length" class="text-secondary small">Add examiners first (Examiners & students page).</div>
        <div class="d-flex flex-wrap gap-3"><div class="form-check" v-for="x in examiners" :key="x.id">
          <input class="form-check-input" type="checkbox" :id="'x' + x.id" :value="x.id" v-model="form.examiner_ids"><label class="form-check-label" :for="'x' + x.id">{{ x.name }}</label></div></div></div>
    </form>
    <template #footer><button class="btn btn-primary" form="ef">Save examination</button></template>
  </Modal>

  <Modal v-if="rub" :title="'Rubric · ' + rub.name" @close="rub = null">
    <p class="small text-secondary">Criteria total {{ rubTotal }} marks (exam maximum is {{ rub.max_marks }}). Final marks are scaled to the exam maximum using each criterion's weightage.</p>
    <Empty v-if="!rubs.length && !rf" text="No criteria yet." />
    <table class="table table-sm align-middle" v-if="rubs.length"><thead><tr><th>Criterion</th><th>Max</th><th>Weight</th><th></th></tr></thead>
      <tbody><tr v-for="r in rubs" :key="r.id"><td>{{ r.criterion }}<div class="small text-secondary">{{ r.description }}</div></td><td>{{ r.max_marks }}</td><td>{{ r.weightage }}</td>
        <td class="text-end text-nowrap"><button class="btn btn-sm btn-link" @click="rf = { ...r }">Edit</button><button class="btn btn-sm btn-link text-danger" @click="delCrit(r)">Remove</button></td></tr></tbody></table>
    <form v-if="rf" @submit.prevent="saveCrit" class="border rounded p-3">
      <div class="mb-2"><label class="form-label">Criterion name</label><input class="form-control" v-model="rf.criterion" required maxlength="120"></div>
      <div class="row"><div class="col-6 mb-2"><label class="form-label">Maximum marks</label><input type="number" step="0.5" min="0.5" class="form-control" v-model="rf.max_marks" required></div>
      <div class="col-6 mb-2"><label class="form-label">Weightage</label><input type="number" step="0.1" min="0.1" class="form-control" v-model="rf.weightage"></div></div>
      <div class="mb-2"><label class="form-label">Description</label><input class="form-control" v-model="rf.description" maxlength="500"></div>
      <button class="btn btn-primary btn-sm">Save criterion</button> <button type="button" class="btn btn-link btn-sm" @click="rf = null">Cancel</button>
    </form>
    <button v-else class="btn btn-outline-primary btn-sm" @click="newCrit">Add criterion</button>
  </Modal></div>`,
};

/* ------------------------------------------------------------ Examiners & students */
export const AdminPeople = {
  components: common,
  setup() {
    const tab = ref('examiners'), list = ref([]), q = ref(''), form = ref(null), creds = ref(null);
    const load = async () => { try { list.value = await get(`/api/admin/${tab.value}` + qs({ q: q.value })); } catch (e) { fail(e); } };
    const sw = (t) => { tab.value = t; load(); };
    const add = () => { form.value = { name: '', email: '', employee_id: '', designation: '', department: '', phone: '' }; };
    const edit = (u) => { form.value = { ...u, password: '' }; };
    const save = async () => {
      try {
        if (form.value.id) { await put('/api/admin/users/' + form.value.id, form.value); toast('Saved'); }
        else { await post('/api/admin/examiners', form.value); toast('Examiner added as Pending. Approve to send credentials.'); }
        form.value = null; load();
      } catch (e) { fail(e); }
    };
    const approve = async (u) => {
      try {
        const r = await post(`/api/admin/examiners/${u.id}/approve`);
        if (r.temp_password) creds.value = { name: u.name, email: u.email, password: r.temp_password };
        else toast('Credentials emailed to ' + u.email);
        load();
      } catch (e) { fail(e); }
    };
    const toggle = async (u) => {
      try { await put('/api/admin/users/' + u.id, { ...u, status: u.status === 'Active' ? 'Inactive' : 'Active' }); load(); } catch (e) { fail(e); }
    };
    onMounted(load);
    return { tab, list, q, form, creds, load, sw, add, edit, save, approve, toggle };
  },
  template: `
  <div><PageHead title="Examiners & students" sub="Add and approve examiners, deactivate accounts, review everyone in the system">
    <button v-if="tab === 'examiners'" class="btn btn-primary" @click="add">Add examiner</button></PageHead>
  <div class="panel">
    <ul class="nav nav-pills mb-3"><li class="nav-item"><a href="#" class="nav-link" :class="{ active: tab === 'examiners' }" @click.prevent="sw('examiners')">Examiners</a></li>
      <li class="nav-item"><a href="#" class="nav-link" :class="{ active: tab === 'students' }" @click.prevent="sw('students')">Students</a></li></ul>
    <input class="form-control mb-3" style="max-width:320px" placeholder="Search by name, email or ID" v-model="q" @input="load" aria-label="Search people">
    <Empty v-if="!list.length" text="Nobody matches yet." />
    <div class="table-responsive" v-else><table class="table align-middle"><thead><tr><th>ID</th><th>Name</th><th>Email</th><th>{{ tab === 'students' ? 'Enrollment' : 'Department' }}</th><th>Phone</th><th>Status</th><th></th></tr></thead>
      <tbody><tr v-for="u in list" :key="u.id"><td>{{ u.id }}</td><td class="fw-semibold">{{ u.name }}<div v-if="u.designation" class="small text-secondary">{{ u.designation }}</div></td><td>{{ u.email }}</td><td>{{ tab === 'students' ? u.enrollment_no : u.department }}</td><td>{{ u.phone }}</td>
        <td><Badge :s="u.status" /></td><td class="text-end text-nowrap">
          <button v-if="u.status === 'Pending'" class="btn btn-sm btn-primary me-1" @click="approve(u)">Approve &amp; email credentials</button>
          <button v-else-if="tab === 'examiners' && u.status === 'Active'" class="btn btn-sm btn-outline-secondary me-1" @click="approve(u)">Resend credentials</button>
          <button class="btn btn-sm btn-outline-primary me-1" @click="edit(u)">Edit</button>
          <button v-if="u.status !== 'Pending'" class="btn btn-sm btn-outline-secondary" @click="toggle(u)">{{ u.status === 'Active' ? 'Deactivate' : 'Activate' }}</button></td></tr></tbody></table></div>
  </div>
  <Modal v-if="form" :title="form.id ? 'Edit user' : 'Add examiner'" @close="form = null">
    <form id="pf" @submit.prevent="save">
      <div class="mb-3"><label class="form-label">Full name</label><input class="form-control" v-model="form.name" required maxlength="100"></div>
      <div class="mb-3" v-if="!form.id"><label class="form-label">Email</label><input type="email" class="form-control" v-model="form.email" required>
        <div class="form-text">The examiner stays Pending until you approve. Approval emails a temporary password.</div></div>
      <template v-if="tab === 'examiners'">
        <div class="row"><div class="col-6 mb-3"><label class="form-label">Employee ID</label><input class="form-control" v-model="form.employee_id" maxlength="30"></div>
        <div class="col-6 mb-3"><label class="form-label">Designation</label><input class="form-control" v-model="form.designation" maxlength="100"></div></div>
        <div class="mb-3"><label class="form-label">Department</label><input class="form-control" v-model="form.department" maxlength="100"></div></template>
      <div class="mb-3"><label class="form-label">Contact phone</label><input class="form-control" v-model="form.phone" pattern="[0-9+ \\-]{7,20}" title="Digits, +, space or -"></div>
      <div class="mb-3" v-if="form.id"><label class="form-label">New password (leave empty to keep)</label><input type="password" class="form-control" v-model="form.password" minlength="6" autocomplete="new-password"></div>
    </form>
    <template #footer><button class="btn btn-primary" form="pf">Save</button></template>
  </Modal>
  <Modal v-if="creds" title="Credentials sent" @close="creds = null">
    <p>No mail server is configured, so the email was saved in <code>backend/outbox/</code>. For this demo, give these credentials to the examiner:</p>
    <p class="mb-1"><b>{{ creds.name }}</b></p><p>Email: {{ creds.email }}<br>Temporary password: <code>{{ creds.password }}</code></p>
  </Modal></div>`,
};

/* ------------------------------------------------------------ Slots */
export const AdminSlots = {
  components: common,
  setup() {
    const list = ref([]), exams = ref([]), f = reactive({ exam_id: '', status: '' });
    const rs = ref(null), ce = ref(null), eligible = ref([]);
    const load = async () => { try { list.value = await get('/api/admin/slots' + qs(f)); } catch (e) { fail(e); } };
    onMounted(async () => { load(); exams.value = await get('/api/admin/exams'); });
    const openRes = (s) => { rs.value = { id: s.id, date: s.date, start_time: s.start_time, end_time: s.end_time }; };
    const doRes = async () => { try { await put(`/api/admin/slots/${rs.value.id}/reschedule`, rs.value); toast('Slot rescheduled'); rs.value = null; load(); } catch (e) { fail(e); } };
    const openEx = async (s) => { eligible.value = (await get('/api/admin/exams/' + s.exam_id)).examiners; ce.value = { id: s.id, examiner_id: s.examiner_id }; };
    const doEx = async () => { try { await put(`/api/admin/slots/${ce.value.id}/examiner`, { examiner_id: ce.value.examiner_id }); toast('Examiner changed'); ce.value = null; load(); } catch (e) { fail(e); } };
    return { list, exams, f, load, rs, ce, eligible, openRes, doRes, openEx, doEx, t12, fdate };
  },
  template: `
  <div><PageHead title="Examiner slots" sub="All slots created by examiners. Reschedule or reassign only in exceptional cases." />
  <div class="panel">
    <div class="row g-2 mb-3"><div class="col-md-5"><select class="form-select" v-model="f.exam_id" @change="load" aria-label="Examination"><option value="">All examinations</option><option v-for="e in exams" :key="e.id" :value="e.id">{{ e.name }}</option></select></div>
      <div class="col-md-3"><select class="form-select" v-model="f.status" @change="load" aria-label="Status"><option value="">Any status</option><option>Available</option><option>Full</option><option>Completed</option></select></div></div>
    <Empty v-if="!list.length" text="No slots yet. Examiners create slots while slot creation is open." />
    <div class="table-responsive" v-else><table class="table align-middle"><thead><tr><th>Examination</th><th>Examiner</th><th>When</th><th>Seats</th><th>Status</th><th></th></tr></thead>
      <tbody><tr v-for="s in list" :key="s.id"><td>{{ s.exam_name }}</td><td>{{ s.examiner_name }}</td><td>{{ fdate(s.date) }}<br><small>{{ t12(s.start_time) }} - {{ t12(s.end_time) }}</small></td>
        <td>{{ s.booked }} / {{ s.capacity }}</td><td><Badge :s="s.status" /></td>
        <td class="text-end text-nowrap"><template v-if="s.status !== 'Completed' && s.status !== 'Cancelled'"><button class="btn btn-sm btn-outline-primary me-1" @click="openRes(s)">Reschedule</button>
        <button class="btn btn-sm btn-outline-secondary" @click="openEx(s)">Change examiner</button></template></td></tr></tbody></table></div>
  </div>
  <Modal v-if="rs" title="Reschedule slot" @close="rs = null"><form id="rsf" @submit.prevent="doRes">
    <p class="small text-secondary">Students booked into this slot will be notified.</p>
    <div class="mb-3"><label class="form-label">Date</label><input type="date" class="form-control" v-model="rs.date" required></div>
    <div class="row"><div class="col-6 mb-3"><label class="form-label">Start</label><input type="time" class="form-control" v-model="rs.start_time" required></div>
    <div class="col-6 mb-3"><label class="form-label">End</label><input type="time" class="form-control" v-model="rs.end_time" required></div></div></form>
    <template #footer><button class="btn btn-primary" form="rsf">Reschedule</button></template></Modal>
  <Modal v-if="ce" title="Change examiner" @close="ce = null"><form id="cef" @submit.prevent="doEx">
    <label class="form-label">Assigned examiner</label><select class="form-select" v-model="ce.examiner_id" required><option v-for="x in eligible" :key="x.id" :value="x.id">{{ x.name }}</option></select></form>
    <template #footer><button class="btn btn-primary" form="cef">Change examiner</button></template></Modal></div>`,
};

/* ------------------------------------------------------------ Bookings */
export const AdminBookings = {
  components: common,
  setup() {
    const list = ref([]), f = reactive({ q: '', status: '' }), mv = ref(null), options = ref([]);
    const load = async () => { try { list.value = await get('/api/admin/bookings' + qs(f)); } catch (e) { fail(e); } };
    onMounted(load);
    const openMove = async (b) => {
      options.value = (await get('/api/admin/slots' + qs({ exam_id: b.exam_id, status: 'Available' }))).filter((s) => s.id !== b.slot_id);
      mv.value = { booking: b, slot_id: '' };
    };
    const doMove = async () => {
      try { await post(`/api/admin/bookings/${mv.value.booking.id}/reschedule`, { slot_id: mv.value.slot_id }); toast('Booking moved'); mv.value = null; load(); } catch (e) { fail(e); }
    };
    return { list, f, load, mv, options, openMove, doMove, t12, fdate };
  },
  template: `
  <div><PageHead title="Bookings" sub="Every booking with its examiner and outcome" />
  <div class="panel">
    <div class="row g-2 mb-3"><div class="col-md-5"><input class="form-control" placeholder="Search student, exam or examiner" v-model="f.q" @input="load" aria-label="Search bookings"></div>
      <div class="col-md-3"><select class="form-select" v-model="f.status" @change="load" aria-label="Status"><option value="">Any status</option><option>Booked</option><option>Cancelled</option><option>Completed</option></select></div></div>
    <Empty v-if="!list.length" text="No bookings match." />
    <div class="table-responsive" v-else><table class="table align-middle"><thead><tr><th>Student</th><th>Examination</th><th>Examiner</th><th>When</th><th>Status</th><th>Marks</th><th></th></tr></thead>
      <tbody><tr v-for="b in list" :key="b.id"><td>{{ b.student_name }}<br><small class="text-secondary">{{ b.student_email }}</small></td><td>{{ b.exam_name }}</td><td>{{ b.examiner_name }}</td>
        <td>{{ fdate(b.date) }}<br><small>{{ t12(b.start_time) }}</small></td><td><Badge :s="b.status" /></td>
        <td>{{ b.total_marks != null ? b.total_marks + ' / ' + b.max_marks : '-' }}</td>
        <td class="text-end"><button v-if="b.status === 'Booked' && b.total_marks == null" class="btn btn-sm btn-outline-primary" @click="openMove(b)">Move</button></td></tr></tbody></table></div>
  </div>
  <Modal v-if="mv" :title="'Move ' + mv.booking.student_name" @close="mv = null"><form id="mvf" @submit.prevent="doMove">
    <p class="small text-secondary">Pick another available slot of {{ mv.booking.exam_name }}. This also reassigns the student to that slot's examiner.</p>
    <Empty v-if="!options.length" text="No other available slots." />
    <select v-else class="form-select" v-model="mv.slot_id" required aria-label="Target slot"><option value="" disabled>Choose a slot</option>
      <option v-for="s in options" :key="s.id" :value="s.id">{{ fdate(s.date) }} {{ t12(s.start_time) }} · {{ s.examiner_name }} · {{ s.available_seats }} seat(s)</option></select></form>
    <template #footer><button class="btn btn-primary" form="mvf" :disabled="!options.length">Move student</button></template></Modal></div>`,
};

/* ------------------------------------------------------------ Search */
export const AdminSearch = {
  components: common,
  setup() {
    const q = ref(''), r = ref(null);
    const run = async () => { try { r.value = await get('/api/admin/search' + qs({ q: q.value })); } catch (e) { fail(e); } };
    return { q, r, run, fdate };
  },
  template: `
  <div><PageHead title="Search" sub="Students, examiners, examinations and bookings in one go" />
  <form class="d-flex gap-2 mb-4" style="max-width:520px" @submit.prevent="run"><input class="form-control" v-model="q" placeholder="Name, email, ID, exam, course…" required aria-label="Search"><button class="btn btn-primary">Search</button></form>
  <div v-if="r" class="row g-3">
    <div class="col-lg-6"><div class="panel"><h5>Students ({{ r.students.length }})</h5><div v-for="s in r.students" :key="s.id" class="py-1">{{ s.name }} <small class="text-secondary">{{ s.email }} {{ s.enrollment_no }}</small></div><Empty v-if="!r.students.length" text="None" /></div></div>
    <div class="col-lg-6"><div class="panel"><h5>Examiners ({{ r.examiners.length }})</h5><div v-for="s in r.examiners" :key="s.id" class="py-1">{{ s.name }} <small class="text-secondary">{{ s.email }} {{ s.department }}</small></div><Empty v-if="!r.examiners.length" text="None" /></div></div>
    <div class="col-lg-6"><div class="panel"><h5>Examinations ({{ r.exams.length }})</h5><div v-for="s in r.exams" :key="s.id" class="py-1">{{ s.name }} <Badge :s="s.status" /> <small class="text-secondary">{{ s.course_code }}</small></div><Empty v-if="!r.exams.length" text="None" /></div></div>
    <div class="col-lg-6"><div class="panel"><h5>Bookings ({{ r.bookings.length }})</h5><div v-for="s in r.bookings" :key="s.id" class="py-1">{{ s.student_name }} · {{ s.exam_name }} · {{ fdate(s.date) }} <Badge :s="s.status" /></div><Empty v-if="!r.bookings.length" text="None" /></div></div>
  </div></div>`,
};

/* ------------------------------------------------------------ Reports */
export const AdminReports = {
  components: common,
  setup() {
    const d = ref(null);
    onMounted(async () => { try { d.value = await get('/api/admin/reports'); } catch (e) { fail(e); } });
    const sendMonthly = async () => { try { toast((await post('/api/admin/reports/monthly')).message); } catch (e) { fail(e); } };
    return { d, sendMonthly };
  },
  template: `
  <div><PageHead title="Reports & analytics" sub="Participation, results and examiner activity">
    <button class="btn btn-outline-primary" @click="sendMonthly">Email last month's report now</button></PageHead>
  <div v-if="d">
    <h5 class="mb-2">This month</h5>
    <div class="row g-3 mb-4">
      <div class="col-6 col-lg-2"><div class="tile"><div class="score">{{ d.month_report.exams_conducted }}</div><div class="lbl">Exams conducted</div></div></div>
      <div class="col-6 col-lg-2"><div class="tile"><div class="score">{{ d.month_report.participants }}</div><div class="lbl">Participants</div></div></div>
      <div class="col-6 col-lg-2"><div class="tile"><div class="score">{{ d.month_report.examiners_involved }}</div><div class="lbl">Examiners involved</div></div></div>
      <div class="col-6 col-lg-2"><div class="tile"><div class="score">{{ d.month_report.students_evaluated }}</div><div class="lbl">Students evaluated</div></div></div>
      <div class="col-6 col-lg-2"><div class="tile"><div class="score">{{ d.month_report.completed_bookings }}</div><div class="lbl">Completed bookings</div></div></div>
      <div class="col-6 col-lg-2"><div class="tile pen"><div class="score">{{ d.month_report.pending_evaluations }}</div><div class="lbl">Pending evaluations</div></div></div></div>
    <h5 class="mb-2">Results overall (pass mark {{ d.summary.pass_mark_percent }}%)</h5>
    <div class="row g-3 mb-4">
      <div class="col-6 col-lg-3"><div class="tile"><div class="score">{{ d.summary.results_published }}</div><div class="lbl">Exams with published results</div></div></div>
      <div class="col-6 col-lg-3"><div class="tile"><div class="score">{{ d.summary.pass_percent }}%</div><div class="lbl">Pass rate ({{ d.summary.passed }} passed, {{ d.summary.failed }} failed)</div></div></div>
      <div class="col-6 col-lg-3"><div class="tile"><div class="score">{{ d.summary.evaluated }}</div><div class="lbl">Evaluations recorded</div></div></div>
      <div class="col-6 col-lg-3"><div class="tile"><div class="score">{{ d.summary.examiners }}</div><div class="lbl">Active examiners</div></div></div></div>
    <div class="row g-3 mb-4">
      <div class="col-lg-6"><div class="panel"><h5>Pass / fail by examination</h5><Empty v-if="!d.pass_fail.length" text="No evaluations yet." />
        <MultiChart v-else stacked :labels="d.pass_fail.map(x => x.label)" :datasets="[{ label: 'Passed', data: d.pass_fail.map(x => x.passed), backgroundColor: '#2B7A4B' }, { label: 'Failed', data: d.pass_fail.map(x => x.failed), backgroundColor: '#B4441B' }]" /></div></div>
      <div class="col-lg-6"><div class="panel"><h5>Monthly exam participation</h5><Empty v-if="!d.monthly_participation.length" text="No bookings yet." />
        <ChartBox v-else type="line" :items="d.monthly_participation" label="Participants" /></div></div>
      <div class="col-lg-6"><div class="panel"><h5>Popular examinations</h5><ChartBox :items="d.popular_exams" label="Bookings" /></div></div>
      <div class="col-lg-6"><div class="panel"><h5>Most active examiners this month</h5>
        <Empty v-if="!d.month_report.active_examiners.length" text="No evaluations this month yet." />
        <ChartBox v-else :items="d.month_report.active_examiners.map(x => ({ label: x.name, value: x.evaluations }))" label="Evaluations" /></div></div></div>
    <div class="panel"><h5>Examination summary</h5><div class="table-responsive"><table class="table"><thead><tr><th>Examination</th><th>Status</th><th>Bookings</th><th>Evaluated</th><th>Average marks</th></tr></thead>
      <tbody><tr v-for="e in d.exam_summary" :key="e.name"><td>{{ e.name }}</td><td><Badge :s="e.status" /></td><td>{{ e.bookings }}</td><td>{{ e.evaluated }}</td><td>{{ e.avg_marks != null ? e.avg_marks + ' / ' + e.max_marks : '-' }}</td></tr></tbody></table></div></div>
  </div></div>`,
};
