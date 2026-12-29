// AuthContext - manages authentication state across the app

import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react';
import {
  getAccessToken,
  clearAuthData,
  logoutUser,
  getUserData,
  saveAuthData,
  fetchUserProfile,
  checkIsAdmin,
} from '../utils/auth';
import { useMessages } from './MessageContext';

const ADMIN_POLL_INTERVAL_MS = 30000;

const AuthContext = createContext(null);

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

export const AuthProvider = ({ children }) => {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [user, setUser] = useState(null);
  const [isAdmin, setIsAdmin] = useState(false);
  const [isAdminChecked, setIsAdminChecked] = useState(false);
  const adminCheckSeqRef = useRef(0);
  const { showError } = useMessages();

  const resetAdminState = useCallback(() => {
    adminCheckSeqRef.current += 1;
    setIsAdmin(false);
    setIsAdminChecked(false);
  }, []);

  const refreshAdminStatus = useCallback(async () => {
    const seq = ++adminCheckSeqRef.current;
    try {
      const allowed = await checkIsAdmin();
      if (seq === adminCheckSeqRef.current) {
        setIsAdmin(allowed);
        setIsAdminChecked(true);
      }
      return allowed;
    } catch {
      if (seq === adminCheckSeqRef.current) {
        setIsAdmin(false);
        setIsAdminChecked(true);
      }
      return false;
    }
  }, []);

  const checkAuth = useCallback(async () => {
    setIsLoading(true);
    try {
      // Small delay to ensure cookies are properly set after login
      await new Promise(resolve => setTimeout(resolve, 100));
      
      const token = await getAccessToken();
      
      // Get user info from localStorage
      const userData = getUserData();
      
      // Only consider authenticated if we have BOTH token AND user data
      if (token && userData) {
        setIsAuthenticated(true);
        setUser(userData);
        
        // Fetch fresh profile data from backend to ensure username is up to date
        const profileResult = await fetchUserProfile();
        if (profileResult.ok && profileResult.data) {
          setUser(profileResult.data);
        } else if (!profileResult.ok && profileResult.error) {
          showError({
            title: 'Profile Sync Failed',
            message: typeof profileResult.error === 'string'
              ? profileResult.error
              : 'We could not refresh your profile data right now.',
          });
        }
      } else {
        // Either no token or no user data - clear everything and set as unauthenticated
        setIsAuthenticated(false);
        setUser(null);
        resetAdminState();
        if (!userData) {
          clearAuthData(); // Clear any partial data
        }
      }
    } catch (error) {
      console.error('Auth check error:', error);
      showError({
        title: 'Session Check Failed',
        message: 'We could not confirm your session. Please sign in again.',
      });
      setIsAuthenticated(false);
      setUser(null);
      resetAdminState();
      clearAuthData();
    } finally {
      setIsLoading(false);
    }
  }, [resetAdminState, showError]);

  const login = useCallback((authData) => {
    // Save auth data to localStorage
    const userId = authData.user_id || authData.id;
    const userEmail = authData.user_email || authData.email;
    const username = authData.username;

    saveAuthData({
      user_id: userId,
      user_email: userEmail,
      username
    });
    
    setIsAuthenticated(true);
    setUser({ 
      id: userId, 
      email: userEmail,
      username
    });
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutUser();
    } catch (error) {
      console.error('Logout error:', error);
      showError({
        title: 'Logout Failed',
        message: 'We could not end the session cleanly. Your local session data was cleared anyway.',
      });
    } finally {
      setIsAuthenticated(false);
      setUser(null);
      resetAdminState();
      // Force a re-check after logout
      setTimeout(() => {
        checkAuth();
      }, 100);
    }
  }, [checkAuth, resetAdminState, showError]);

  // Check authentication on mount
  useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  // Continuously verify admin status from GET /api/is_admin/ while authenticated
  useEffect(() => {
    if (!isAuthenticated) {
      resetAdminState();
      return undefined;
    }

    refreshAdminStatus();

    const intervalId = window.setInterval(refreshAdminStatus, ADMIN_POLL_INTERVAL_MS);
    const handleFocus = () => {
      refreshAdminStatus();
    };
    const handleVisibilityChange = () => {
      if (document.visibilityState === 'visible') {
        refreshAdminStatus();
      }
    };

    window.addEventListener('focus', handleFocus);
    document.addEventListener('visibilitychange', handleVisibilityChange);

    return () => {
      window.clearInterval(intervalId);
      window.removeEventListener('focus', handleFocus);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    };
  }, [isAuthenticated, refreshAdminStatus, resetAdminState]);

  // Listen for storage events (for multi-tab sync)
  useEffect(() => {
    const handleStorageChange = (e) => {
      if (e.key === 'user_id' || e.key === 'user_email') {
        checkAuth();
      }
    };

    window.addEventListener('storage', handleStorageChange);
    return () => window.removeEventListener('storage', handleStorageChange);
  }, [checkAuth]);

  const value = {
    isAuthenticated,
    isLoading,
    user,
    isAdmin,
    isAdminChecked,
    refreshAdminStatus,
    login,
    logout,
    checkAuth
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
};

export default AuthContext;
