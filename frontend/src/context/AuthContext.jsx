import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import {
  fetchCurrentUser,
  loginUser,
  logoutUser,
  registerUnauthorizedHandler,
  signupUser,
} from '../services/analyticsService';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [authStatus, setAuthStatus] = useState('loading'); // 'loading' | 'authenticated' | 'unauthenticated'

  const verifySession = useCallback(async (signal) => {
    setAuthStatus('loading');
    try {
      const profile = await fetchCurrentUser(signal);
      setUser(profile);
      setAuthStatus('authenticated');
    } catch (err) {
      if (err.name === 'AbortError') return;
      setUser(null);
      setAuthStatus('unauthenticated');
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    verifySession(controller.signal);
    registerUnauthorizedHandler(() => {
      setUser(null);
      setAuthStatus('unauthenticated');
    });
    return () => {
      controller.abort();
      registerUnauthorizedHandler(null);
    };
  }, [verifySession]);

  const login = useCallback(async (credentials) => {
    const session = await loginUser(credentials);
    setUser(session.user);
    setAuthStatus('authenticated');
    return session;
  }, []);

  const signup = useCallback(async (payload) => {
    const session = await signupUser(payload);
    setUser(session.user);
    setAuthStatus('authenticated');
    return session;
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutUser();
    } catch {
      // Clear local session state even if API is unreachable
    } finally {
      setUser(null);
      setAuthStatus('unauthenticated');
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        authStatus,
        isAuthenticated: authStatus === 'authenticated' && Boolean(user),
        login,
        signup,
        logout,
        verifySession,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider');
  }
  return ctx;
}
