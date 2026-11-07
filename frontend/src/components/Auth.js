import { store, fail, toast } from '../store.js';
import { post, get, TOKEN_KEY } from '../api.js';
const { reactive, ref, onMounted } = Vue;

export default {
  setup() {
    const mode = ref('login');
    const f = reactive({ name: '', email: '', password: '', phone: '', enrollment_no: '' });
    const busy = ref(false);
    const submit = async () => {
      busy.value = true;
      try {
        const res = await post(mode.value === 'login' ? '/api/auth/login' : '/api/auth/register', { ...f });
        localStorage.setItem(TOKEN_KEY, res.token);  // JWT, sent as a Bearer header on every API call
        store.user = res.user;
        if (mode.value === 'register') toast('Account created. Welcome!');
        window.dispatchEvent(new Event('emp-login'));
      } catch (e) { fail(e); } finally { busy.value = false; }
    };
    const landing = ref(null);
    onMounted(async () => { try { landing.value = await get('/api/public/landing'); } catch (e) { /* optional */ } });
    return { mode, f, submit, busy, landing };
  },
  template: `
  <div class="auth">
    <section class="auth-hero">
      <h1>Book your viva. Get graded fairly.</h1>
      <p>One place for examination slots, rubric-based marking and published results.</p>
      <div class="sheet">Viva · Practical · Project demo<br>Rubric score: <b>17</b> / 20</div>
      <p v-if="landing && landing.open_count" class="mt-4 mb-0">{{ landing.open_count }} examination(s) open for booking: {{ landing.open_exams.map(e => e.name).join(', ') }}</p>
    </section>
    <section class="auth-form"><div class="box">
      <h3 class="mb-1">{{ mode === 'login' ? 'Log in' : 'Create student account' }}</h3>
      <p class="text-secondary">{{ mode === 'login' ? 'Admins, examiners and students log in here.' : 'Only students can self-register.' }}</p>
      <form @submit.prevent="submit">
        <template v-if="mode === 'register'">
          <div class="mb-3"><label class="form-label" for="n">Full name</label><input id="n" class="form-control" v-model="f.name" required maxlength="100"></div>
        </template>
        <div class="mb-3"><label class="form-label" for="e">Email</label><input id="e" type="email" class="form-control" v-model="f.email" required autocomplete="username"></div>
        <div class="mb-3"><label class="form-label" for="p">Password</label><input id="p" type="password" class="form-control" v-model="f.password" required minlength="6" autocomplete="current-password"></div>
        <template v-if="mode === 'register'">
          <div class="row"><div class="col-6 mb-3"><label class="form-label" for="en">Enrollment no.</label><input id="en" class="form-control" v-model="f.enrollment_no" maxlength="30"></div>
          <div class="col-6 mb-3"><label class="form-label" for="ph">Phone</label><input id="ph" class="form-control" v-model="f.phone" pattern="[0-9+ \\-]{7,20}" title="Digits, +, space or -"></div></div>
        </template>
        <button class="btn btn-primary w-100" :disabled="busy">{{ mode === 'login' ? 'Log in' : 'Create account' }}</button>
      </form>
      <p class="mt-3 mb-0 small">
        <a v-if="mode === 'login'" href="#" @click.prevent="mode = 'register'">New student? Create an account</a>
        <a v-else href="#" @click.prevent="mode = 'login'">Already registered? Log in</a>
      </p>
    </div></section>
  </div>`,
};
