async function req(path, opts = {}) {
  const r = await fetch(`/api${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...opts,
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  })
  const data = await r.json().catch(() => ({}))
  if (r.status === 404 && /child not found|teacher not found/.test(String(data.detail))) {
    // the server was reset (free hosting wipes its disk on a new deploy): forget the old sign-in and start fresh
    const teacher = /teacher/.test(data.detail)
    localStorage.removeItem(teacher ? 'bolona.teacher' : 'bolona.kid')
    sessionStorage.setItem('bolona.notice', teacher ? 'Bolona was refreshed, so please sign in again.' : 'Bolona was refreshed, so please join again. It takes 10 seconds!')
    setTimeout(() => location.reload(), 1200)
  }
  if (!r.ok) throw new Error(typeof data.detail === 'string' ? data.detail : `Something went wrong (${r.status})`)
  return data
}
const post = (path, body) => req(path, { method: 'POST', body })

export const api = {
  health: () => req('/health'),
  languages: () => req('/languages'),
  subjects: () => req('/subjects'),
  // kid
  join: (body) => post('/kid/join', body),
  kid: (id) => req(`/kid/${id}`),
  updateKid: (id, body) => req(`/kid/${id}`, { method: 'PUT', body }),
  addElder: (id, body) => post(`/kid/${id}/elders`, body),
  removeElder: (id, eid) => req(`/kid/${id}/elders/${eid}`, { method: 'DELETE' }),
  diary: (id) => req(`/kid/${id}/diary`),
  items: (childId, classId) => req(`/items?child_id=${childId}&class_id=${classId || ''}`),
  greet: (body) => post('/greet', body),
  turn: (body) => post('/turn', body),
  guruStart: (body) => post('/guru/start', body),
  guruTurn: (body) => post('/guru/turn', body),
  dictionary: (id) => req(`/kid/${id}/dictionary`),
  memory: (id) => req(`/kid/${id}/memory`),
  clearMemory: (id) => req(`/kid/${id}/memory`, { method: 'DELETE' }),
  deleteKid: (id) => req(`/kid/${id}`, { method: 'DELETE' }),
  finishGame: (body) => post('/games/finish', body),
  chatStart: (body) => post('/chat/start', body),
  chatTurn: (body) => post('/chat/turn', body),
  guardian: (t) => req(`/guardian/${t}`),
  guardianSettings: (t, body) => req(`/guardian/${t}/settings`, { method: 'PUT', body }),
  guardianSeen: (t, id) => post(`/guardian/${t}/alerts/${id}/seen`, {}),
  guardianForget: (t) => req(`/guardian/${t}/memory`, { method: 'DELETE' }),
  resolveFlag: (id, body) => post(`/flags/${id}`, body),
  customWords: (cid, tid) => req(`/class/${cid}/custom-words?teacher_id=${tid}`),
  addCustomWord: (cid, body) => post(`/class/${cid}/custom-words`, body),
  deleteCustomWord: (cid, id, tid) => req(`/class/${cid}/custom-words/${id}?teacher_id=${tid}`, { method: 'DELETE' }),
  kidHomework: (id) => req(`/kid/${id}/homework`),
  submitHomework: (hid, childId) => post(`/homework/${hid}/submit`, { child_id: childId }),
  feedback: (id) => req(`/kid/${id}/feedback`),
  feedbackSeen: (id, sid) => post(`/kid/${id}/feedback/${sid}/seen`, {}),
  createHomework: (cid, body) => post(`/class/${cid}/homework`, body),
  homeworkList: (cid, tid) => req(`/class/${cid}/homework?teacher_id=${tid}`),
  deleteHomework: (cid, hid, tid) => req(`/class/${cid}/homework/${hid}?teacher_id=${tid}`, { method: 'DELETE' }),
  reviewHomework: (sid, body) => post(`/homework/submissions/${sid}/review`, body),
  roster: (code) => req(`/class-code/${encodeURIComponent(code)}/roster`),
  demoSeed: () => post('/demo/seed', {}),
  streak: (id) => req(`/kid/${id}/streak`),
  weekly: (token) => req(`/guardian/${token}/weekly`),
  checks: (id) => req(`/kid/${id}/checks`),
  verify: (token) => req(`/verify/${token}`),
  vote: (token, body) => post(`/verify/${token}`, body),
  // teacher
  teacherLogin: (body) => post('/teacher/login', body),
  teacherClasses: (tid) => req(`/teacher/${tid}/classes`),
  createClass: (tid, body) => post(`/teacher/${tid}/classes`, body),
  classDashboard: (cid, tid) => req(`/class/${cid}/dashboard?teacher_id=${tid}`),
  reviewWord: (id, approve, dialect) => post(`/new-words/${id}`, { approve, dialect }),
}
