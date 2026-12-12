import { lazy, Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate, Outlet } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { ToastProvider } from './context/ToastContext';
import { AppShell } from './components/layout/AppShell';
import { LandingPage } from './pages/LandingPage';
import { LoginPage } from './pages/LoginPage';
import { RegisterPage } from './pages/RegisterPage';
import { StudentRoute, AdminRoute } from './components/auth/RouteGuards';

const LeaderboardPage = lazy(() =>
  import('./pages/LeaderboardPage').then((m) => ({ default: m.LeaderboardPage }))
);
const StudentProfilePage = lazy(() =>
  import('./pages/StudentProfilePage').then((m) => ({ default: m.StudentProfilePage }))
);
const AdminDashboardPage = lazy(() =>
  import('./pages/AdminDashboardPage').then((m) => ({ default: m.AdminDashboardPage }))
);
const AdminExportPage = lazy(() =>
  import('./pages/AdminExportPage').then((m) => ({ default: m.AdminExportPage }))
);
const GitHubCallbackPage = lazy(() =>
  import('./pages/GitHubCallbackPage').then((m) => ({ default: m.GitHubCallbackPage }))
);

function WorkspaceLayout() {
  return (
    <AppShell>
      <Suspense
        fallback={
          <div className="flex min-h-[240px] items-center justify-center text-sm text-ink-muted">
            Loading...
          </div>
        }
      >
        <Outlet />
      </Suspense>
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
