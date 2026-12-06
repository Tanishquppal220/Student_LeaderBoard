import { BrowserRouter, Routes, Route, Navigate, Outlet } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { ToastProvider } from './context/ToastContext';
import { AppShell } from './components/layout/AppShell';
import { LandingPage } from './pages/LandingPage';
import { LoginPage } from './pages/LoginPage';
import { RegisterPage } from './pages/RegisterPage';
import { StudentProfilePage } from './pages/StudentProfilePage';
import { AdminDashboardPage } from './pages/AdminDashboardPage';
import { AdminExportPage } from './pages/AdminExportPage';
import { GitHubCallbackPage } from './pages/GitHubCallbackPage';
import { LeaderboardPage } from './pages/LeaderboardPage';
import { StudentRoute, AdminRoute } from './components/auth/RouteGuards';

function WorkspaceLayout() {
  return (
    <AppShell>
      <Outlet />
    </AppShell>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <Routes>
            {/* Unified Collapsible Sidebar Shell across all pages */}
            <Route element={<WorkspaceLayout />}>
              <Route path="/" element={<LandingPage />} />
              <Route path="/leaderboard" element={<LeaderboardPage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />

              {/* OAuth Callback */}
              <Route
                path="/auth/callback/github"
                element={
                  <StudentRoute>
                    <GitHubCallbackPage />
                  </StudentRoute>
                }
              />

              {/* Protected Student Portal */}
              <Route
                path="/student"
                element={
                  <StudentRoute>
                    <StudentProfilePage section="portfolio" />
                  </StudentRoute>
                }
              />
              <Route
                path="/student/platforms"
                element={
                  <StudentRoute>
                    <StudentProfilePage section="platforms" />
                  </StudentRoute>
                }
              />
              <Route
                path="/student/breakdown"
                element={
                  <StudentRoute>
                    <StudentProfilePage section="breakdown" />
                  </StudentRoute>
                }
              />

              {/* Protected Admin Console */}
              <Route
                path="/admin"
                element={
                  <AdminRoute>
                    <AdminDashboardPage />
                  </AdminRoute>
                }
              />
              <Route
                path="/admin/export"
                element={
                  <AdminRoute>
                    <AdminExportPage />
                  </AdminRoute>
                }
              />
            </Route>

            {/* Catch-all */}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
