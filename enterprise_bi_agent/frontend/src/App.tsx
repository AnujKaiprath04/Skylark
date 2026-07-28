import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ThemeProvider } from './context/ThemeContext';
import { Layout } from './components/Layout';
import { Login } from './pages/Login';
import { Register } from './pages/Register';
import { Dashboard } from './pages/Dashboard';
import { DataManager } from './pages/DataManager';
import { DashboardBuilder } from './pages/DashboardBuilder';
import { AIChat } from './pages/AIChat';
import { Predictive } from './pages/Predictive';
import { Loader } from 'lucide-react';

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { token, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950">
        <Loader className="animate-spin h-8 w-8 text-sky-500" />
      </div>
    );
  }

  if (!token) {
    return <Navigate to="/login" replace />;
  }

  return <>{children}</>;
};

const PlaceholderPage: React.FC<{ name: string }> = ({ name }) => (
  <div className="space-y-4">
    <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100">{name}</h1>
    <div className="glass-card p-8 rounded-2xl min-h-[400px] flex items-center justify-center text-slate-400">
      {name} features will be implemented in the upcoming phases.
    </div>
  </div>
);

export const App: React.FC = () => {
  return (
    <ThemeProvider>
      <AuthProvider>
        <Router>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            
            <Route path="/" element={
              <ProtectedRoute>
                <Layout>
                  <Dashboard />
                </Layout>
              </ProtectedRoute>
            } />

            <Route path="/data" element={
              <ProtectedRoute>
                <Layout>
                  <DataManager />
                </Layout>
              </ProtectedRoute>
            } />

            <Route path="/builder" element={
              <ProtectedRoute>
                <Layout>
                  <DashboardBuilder />
                </Layout>
              </ProtectedRoute>
            } />

            <Route path="/agent" element={
              <ProtectedRoute>
                <Layout>
                  <AIChat />
                </Layout>
              </ProtectedRoute>
            } />

            <Route path="/predictive" element={
              <ProtectedRoute>
                <Layout>
                  <Predictive />
                </Layout>
              </ProtectedRoute>
            } />

            <Route path="/settings" element={
              <ProtectedRoute>
                <Layout>
                  <PlaceholderPage name="Settings" />
                </Layout>
              </ProtectedRoute>
            } />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Router>
      </AuthProvider>
    </ThemeProvider>
  );
};

export default App;
