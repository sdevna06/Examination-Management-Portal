import { store, toast } from './store.js';
import { get, post, TOKEN_KEY } from './api.js';
import Auth from './components/Auth.js';
import Profile from './components/Profile.js';
import Notifications from './components/Notifications.js';
import { AdminDashboard, AdminCourses, AdminExams, AdminPeople, AdminSlots, AdminBookings, AdminSearch, AdminReports } from './components/admin.js';
import { ExaminerDashboard, ExaminerExams, ExaminerSlots, ExaminerEvaluate } from './components/examiner.js';
import { StudentDashboard, StudentExams, StudentBookings, StudentResults } from './components/student.js';

const { createApp, ref, computed, onMounted, onBeforeUnmount } = Vue;

const NAV = {
  admin: [['/admin', 'Dashboard'], ['/admin/courses', 'Courses'], ['/admin/exams', 'Examinations'], ['/admin/people', 'Examiners & students'],
    ['/admin/slots', 'Slots'], ['/admin/bookings', 'Bookings'], ['/admin/search', 'Search'], ['/admin/reports', 'Reports']],
  examiner: [['/examiner', 'Dashboard'], ['/examiner/exams', 'My examinations'], ['/examiner/slots', 'My slots'], ['/examiner/evaluate', 'Evaluations']],
  student: [['/student', 'Dashboard'], ['/student/exams', 'Examinations'], ['/student/bookings', 'My bookings'], ['/student/results', 'Results']],
};
const ROUTES = {
  '/admin': AdminDashboard, '/admin/courses': AdminCourses, '/admin/exams': AdminExams, '/admin/people': AdminPeople,
  '/admin/slots': AdminSlots, '/admin/bookings': AdminBookings, '/admin/search': AdminSearch, '/admin/reports': AdminReports,
  '/examiner': ExaminerDashboard, '/examiner/exams': ExaminerExams, '/examiner/slots': ExaminerSlots, '/examiner/evaluate': ExaminerEvaluate,
  '/student': StudentDashboard, '/student/exams': StudentExams, '/student/bookings': StudentBookings, '/student/results': StudentResults,
  '/profile': Profile,
};

const App = {
  components: { Auth, Notifications },
  setup() {
    const path = ref(location.hash.slice(1) || '/');
    const menu = ref(false);
    const bell = ref(false);
    const unread = ref(0);
    const installEvt = ref(null);
    let timer;
    const onHash = () => { path.value = location.hash.slice(1) || '/'; menu.value = false; };
    const home = (u) => '/' + u.role;

    const view = computed(() => {
      const u = store.user;
      if (!u) return null;
      if (!ROUTES[path.value] || (path.value !== '/profile' && !path.value.startsWith('/' + u.role))) {
        return ROUTES[home(u)];
      }
      return ROUTES[path.value];
    });
    const nav = computed(() => (store.user ? NAV[store.user.role] : []));
    const active = (p) => (view.value === ROUTES[p]);

    const pollUnread = async () => {
      if (store.user?.role !== 'student') return;
      try { unread.value = (await get('/api/student/notifications')).filter((n) => !n.is_read).length; } catch (e) { /* ignore */ }
    };
    const logout = async () => { try { await post('/api/auth/logout'); } catch (e) { /* ignore */ } localStorage.removeItem(TOKEN_KEY); store.user = null; location.hash = '#/login'; };

    onMounted(async () => {
      window.addEventListener('hashchange', onHash);
      window.addEventListener('beforeinstallprompt', (e) => { e.preventDefault(); installEvt.value = e; });
      try { store.user = await get('/api/auth/me'); } catch (e) { store.user = null; }
      store.ready = true;
      if (store.user && (path.value === '/' || path.value === '/login')) location.hash = '#' + home(store.user);
      pollUnread();
      timer = setInterval(pollUnread, 20000);
    });
    onBeforeUnmount(() => { window.removeEventListener('hashchange', onHash); clearInterval(timer); });
    window.addEventListener('emp-login', () => { location.hash = '#' + home(store.user); pollUnread(); });
    window.addEventListener('emp-refresh-bell', pollUnread);

    const install = async () => { installEvt.value.prompt(); await installEvt.value.userChoice; installEvt.value = null; };
    return { store, view, nav, active, logout, menu, bell, unread, installEvt, install };
  },
  template: `
  <div v-if="!store.ready" class="empty">Loading…</div>
  <Auth v-else-if="!store.user" />
  <div v-else class="shell">
    <div class="topbar-m"><span class="brand">EMP</span>
      <button class="btn btn-sm btn-outline-light" @click="menu = !menu" :aria-expanded="menu">Menu</button></div>
    <aside class="side" :class="{ open: menu }">
      <div class="brand">Examination<br>Portal<small>{{ store.user.role === 'admin' ? 'Administration' : store.user.role === 'examiner' ? 'Examiner desk' : 'Student desk' }}</small></div>
      <nav class="nav flex-column gap-1">
        <a v-for="n in nav" :key="n[0]" :href="'#' + n[0]" class="nav-link" :class="{ active: active(n[0]) }">{{ n[1] }}</a>
        <a href="#/profile" class="nav-link" :class="{ active: view && active('/profile') }">Profile</a>
        <a v-if="store.user.role === 'student'" href="#" class="nav-link" @click.prevent="bell = true">Alerts <span v-if="unread" class="badge text-bg-danger ms-1">{{ unread }}</span></a>
      </nav>
      <div class="who"><div class="fw-semibold">{{ store.user.name }}</div><div class="text-white-50 mb-2">{{ store.user.email }}</div>
        <button v-if="installEvt" class="btn btn-sm btn-light w-100 mb-2" @click="install">Add to home screen</button>
        <button class="btn btn-sm btn-outline-light w-100" @click="logout">Log out</button></div>
    </aside>
    <main class="main"><component :is="view" :key="view && view.name" /></main>
    <Notifications v-if="bell" @close="bell = false; unread = 0" />
  </div>
  <div class="toasts" aria-live="polite">
    <div v-for="t in store.toasts" :key="t.id" class="toast show align-items-center border-0" :class="'text-bg-' + t.type" role="status">
      <div class="d-flex"><div class="toast-body">{{ t.message }}</div></div></div>
  </div>`,
};

const app = createApp(App);
app.config.globalProperties.$route = '';
app.mount('#app');
