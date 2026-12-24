import { useEffect } from "react";
import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import Layout from "./components/Layout";
import { AppProvider } from "./context/app";
import { UiProvider } from "./context/ui";
import Activity from "./pages/Activity";
import AddBooks from "./pages/AddBooks";
import Communities from "./pages/Communities";
import CommunityDetail from "./pages/CommunityDetail";
import Discover from "./pages/Discover";
import Library from "./pages/Library";
import Login from "./pages/Login";
import Notifications from "./pages/Notifications";
import Signup from "./pages/Signup";
import { setUnauthorizedHandler } from "./services/api";
import { clearToken, loadToken } from "./services/auth";
import ForgotPassword from "./pages/ForgotPassword";
import ResetPassword from "./pages/ResetPassword";

loadToken(); // before any request is made

function SessionGuard() {
  const navigate = useNavigate();
  useEffect(() => {
    setUnauthorizedHandler(() => {
      clearToken();
      navigate("/login", { replace: true, state: { expired: true } });
    });
  }, [navigate]);
  return <Outlet />;
}

function Private() {
  const location = useLocation();
  if (!loadToken()) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return <AppProvider><Layout /></AppProvider>;
}

export default function App() {
  return (
    <BrowserRouter>
      <UiProvider>
        <Routes>
          <Route element={<SessionGuard />}>
            <Route path="/login" element={<Login />} />
            <Route path="/signup" element={<Signup />} />
            <Route path="/forgot-password" element={<ForgotPassword />} />
            <Route path="/reset-password" element={<ResetPassword />} />
            <Route element={<Private />}>
              <Route path="/discover" element={<Discover />} />
              <Route path="/library" element={<Library />} />
              <Route path="/add" element={<AddBooks />} />
              <Route path="/activity" element={<Activity />} />
              <Route path="/communities" element={<Communities />} />
              <Route path="/communities/:id" element={<CommunityDetail />} />
              <Route path="/notifications" element={<Notifications />} />
            </Route>
            <Route path="*" element={<Navigate to="/discover" replace />} />
          </Route>
        </Routes>
      </UiProvider>
    </BrowserRouter>
  );
}
