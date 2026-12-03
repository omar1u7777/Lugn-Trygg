import React from 'react';
import { useAuth } from '../../contexts/AuthContext';

/** Shown in every page of a demo session: the demo account is read-only. */
const DemoBanner: React.FC = () => {
  const { user } = useAuth();
  if (!user?.demo) return null;
  return (
    <p
      role="status"
      className="mb-4 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900 dark:border-amber-700 dark:bg-amber-900/30 dark:text-amber-100"
    >
      Demoläge: du kan utforska appen, men inget du skriver eller ändrar sparas.
    </p>
  );
};

export default DemoBanner;
