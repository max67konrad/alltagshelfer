import {
  createContext,
  useContext,
  useEffect,
  useState,
} from 'react'

import type {
  ReactNode,
} from 'react'

import {
  getCurrentUser,
  login as apiLogin,
  logout as apiLogout,
} from '../api'

import type {
  User,
} from '../types'


interface AuthContextValue {
  user: User | null
  loading: boolean
  loginUser: (
    username: string,
    password: string,
  ) => Promise<void>
  logoutUser: () => Promise<void>
}


const AuthContext = createContext<
  AuthContextValue | undefined
>(undefined)


export function AuthProvider({
  children,
}: {
  children: ReactNode
}) {
  const [user, setUser] =
    useState<User | null>(null)

  const [loading, setLoading] =
    useState(true)


  useEffect(() => {
    async function checkSession() {
      try {
        const currentUser =
          await getCurrentUser()

        setUser(currentUser)
      } catch {
        setUser(null)
      } finally {
        setLoading(false)
      }
    }

    checkSession()
  }, [])


  async function loginUser(
    username: string,
    password: string,
  ) {
    const loggedInUser =
      await apiLogin(
        username,
        password,
      )

    setUser(loggedInUser)
  }


  async function logoutUser() {
    try {
      await apiLogout()
    } finally {
      setUser(null)
    }
  }


  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        loginUser,
        logoutUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}


export function useAuth() {
  const context =
    useContext(AuthContext)

  if (context === undefined) {
    throw new Error(
      'useAuth must be used inside AuthProvider'
    )
  }

  return context
}
