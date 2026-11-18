import {
  Navigate,
  Outlet,
  useLocation,
} from 'react-router'

import {
  useAuth,
} from './AuthContext'


export default function RequireAuth() {
  const {
    user,
    loading,
  } = useAuth()

  const location =
    useLocation()


  if (loading) {
    return (
      <div className="route-loading">
        Session wird geprüft ...
      </div>
    )
  }


  if (!user) {
    return (
      <Navigate
        to="/login"
        replace
        state={{
          from: location.pathname,
        }}
      />
    )
  }


  return <Outlet />
}
