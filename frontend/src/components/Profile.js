import { store, toast, fail } from '../store.js';
import { put } from '../api.js';
import { PageHead } from './ui.js';
const { reactive } = Vue;

export default {
  name: 'Profile',
  components: { PageHead },
  setup() {
    const u = store.user;
    const f = reactive({ name: u.name, phone: u.phone || '', department: u.department || '', designation: u.designation || '', enrollment_no: u.enrollment_no || '', current_password: '', new_password: '' });
    const save = async () => {
      try { store.user = await put('/api/auth/profile', { ...f }); f.current_password = f.new_password = ''; toast('Profile saved'); } catch (e) { fail(e); }
    };
    return { f, save, store };
  },
  template: `
  <div><PageHead title="Profile" :sub="store.user.email" />
  <form class="panel" style="max-width:560px" @submit.prevent="save">
    <div class="mb-3"><label class="form-label" for="pn">Full name</label><input id="pn" class="form-control" v-model="f.name" required maxlength="100"></div>
    <div class="mb-3"><label class="form-label" for="pp">Phone</label><input id="pp" class="form-control" v-model="f.phone" pattern="[0-9+ \\-]{7,20}" title="Digits, +, space or -"></div>
    <div class="mb-3" v-if="store.user.role === 'student'"><label class="form-label" for="pe">Enrollment number</label><input id="pe" class="form-control" v-model="f.enrollment_no" maxlength="30"></div>
    <template v-else-if="store.user.role === 'examiner'"><div class="mb-3"><label class="form-label" for="pd">Department</label><input id="pd" class="form-control" v-model="f.department" maxlength="100"></div>
    <div class="mb-3"><label class="form-label" for="pg">Designation</label><input id="pg" class="form-control" v-model="f.designation" maxlength="100"></div></template>
    <hr><p class="text-secondary small">Change password (optional)</p>
    <div class="row"><div class="col-sm-6 mb-3"><label class="form-label" for="cp">Current password</label><input id="cp" type="password" class="form-control" v-model="f.current_password" autocomplete="current-password"></div>
    <div class="col-sm-6 mb-3"><label class="form-label" for="np">New password</label><input id="np" type="password" class="form-control" v-model="f.new_password" minlength="6" autocomplete="new-password"></div></div>
    <button class="btn btn-primary">Save changes</button>
  </form></div>`,
};
