import { useEffect, useRef, useState } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { useMessages } from '../contexts/MessageContext';

export default function AdminRoute({ children }) {
  const { isAuthenticated, isLoading, isAdmin, refreshAdminStatus } = useAuth();
  const { showWarning } = useMessages();
  const location = useLocation();
  const [isVerifying, setIsVerifying] = useState(true);
  const [verifiedAllowed, setVerifiedAllowed] = useState(false);
  const warnedRef = useRef(false);

  useEffect(() => {
    let active = true;

    if (isLoading) {
      return undefined;
    }

    if (!isAuthenticated) {
      setVerifiedAllowed(false);
      setIsVerifying(false);
      return undefined;
    }

    if (!verifiedAllowed) {
      setIsVerifying(true);
    }
    refreshAdminStatus().then((allowed) => {
      if (!active) return;
      setVerifiedAllowed(allowed);
      setIsVerifying(false);
      if (!allowed && !warnedRef.current) {
        warnedRef.current = true;
        showWarning('Admin access is required to view this page.');
      }
    });

    return () => {
      active = false;
    };
  }, [isAuthenticated, isLoading, location.pathname, refreshAdminStatus, showWarning, verifiedAllowed]);

  // If background polling revokes admin privileges while already inside /admin
  useEffect(() => {
    if (!isVerifying && verifiedAllowed && !isAdmin) {
      if (!warnedRef.current) {
        warnedRef.current = true;
        showWarning('Your admin privileges are no longer active.');
      }
    }
  }, [isAdmin, isVerifying, showWarning, verifiedAllowed]);

  if (isLoading || (isAuthenticated && isVerifying)) {
    return (
      <div className="min-h-screen bg-slate-950 px-4 py-20 text-slate-100">
        <div className="mx-auto max-w-2xl rounded-3xl border border-white/10 bg-white/5 p-8 text-center backdrop-blur-xl">
          <p className="text-sm uppercase tracking-[0.3em] text-sky-200">Admin Guard</p>
          <h1 className="mt-4 text-3xl font-semibold text-white">Verifying admin privileges</h1>
          <p className="mt-3 text-slate-300">Checking your live admin status with the backend before opening the console.</p>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  }

  if (!verifiedAllowed || !isAdmin) {
    return <Navigate to="/" replace />;
  }

  return children;
}
