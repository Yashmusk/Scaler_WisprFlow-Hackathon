import KidApp from './kid/KidApp'
import TeacherApp from './teacher/TeacherApp'
import Guardian from './Guardian'
import Verify from './Verify'

// Two separate apps behind two addresses: children use "/", teachers use "/teacher".
// Neither screen links to the other, so a child can't wander into the teacher view.
export default function App() {
  if (location.pathname.startsWith('/verify/')) return <Verify />
  if (location.pathname.startsWith('/parent/')) return <Guardian />
  return location.pathname.startsWith('/teacher') ? <TeacherApp /> : <KidApp />
}
