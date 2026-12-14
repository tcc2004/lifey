
import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  Outlet,
} from "react-router-dom";

import { AuthProvider } from "./context/AuthContext";
import ProtectedRoute from "./components/ProtectedRoute";
import AttendancePage from "./pages/AttendancePage";
import Login from "./pages/Login";
import Register from "./pages/Register";
import VerifyEmail from "./pages/VerifyEmail";
import ForgotPassword from "./pages/ForgotPassword";
import ResetPassword from "./pages/ResetPassword";

import Organizations from "./pages/Organizations";
import CompanyWorkspacePage from "./pages/CompanyWorkspace";
import LeavePage from "./pages/LeavePage";
import LifeHubPage from "./pages/LifeHubPage";
import LandingPage from "./pages/LandingPage";
import PreviewPage from "./pages/PreviewPage";
import ProfilePage from "./pages/ProfilePage";
import SettingsPage from "./pages/SettingsPage";
import NotificationsPage from "./pages/NotificationsPage";
import AppLayout from "./components/AppLayout";

function AppLayoutRoute() {
  return (
    <AppLayout>
      <Outlet />
    </AppLayout>
  );
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          {/* Public routes */}
          <Route path="/" element={<LandingPage />} />
          <Route path="/landing" element={<Navigate to="/" replace />} />
          <Route path="/preview" element={<PreviewPage />} />
          <Route path="/demo" element={<Navigate to="/preview" replace />} />
          
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/verify-email" element={<VerifyEmail />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/reset-password" element={<ResetPassword />} />

          {/* Protected routes */}
          <Route element={<ProtectedRoute />}>
            <Route path="/dashboard" element={<Navigate to="/home" replace />} />
            <Route element={<AppLayoutRoute />}>
              <Route path="/home" element={<LifeHubPage />} />
              <Route path="/organizations/:id/life-hub" element={<LifeHubPage />} />
              <Route path="/profile" element={<ProfilePage />} />
              <Route path="/settings" element={<SettingsPage />} />
              <Route path="/notifications" element={<NotificationsPage />} />
              <Route path="/organizations" element={<Organizations />} />
              <Route path="/organizations/:id/workspace" element={<CompanyWorkspacePage />} />
              <Route path="/organizations/:id/attendance" element={<AttendancePage />} />
              <Route path="/organizations/:id/leave" element={<LeavePage />} />
            </Route>
          </Route>
          {/* Fallback */}
          <Route
            path="*"
            element={<Navigate to="/" replace />}
          />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
