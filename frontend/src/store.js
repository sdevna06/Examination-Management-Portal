const { reactive } = Vue;

export const store = reactive({ user: null, ready: false, toasts: [] });

export function toast(message, type = 'success') {
  const t = { id: Date.now() + Math.random(), message, type };
  store.toasts.push(t);
  setTimeout(() => { store.toasts = store.toasts.filter((x) => x.id !== t.id); }, 4200);
}
export const fail = (e) => toast(e.message || String(e), 'danger');
