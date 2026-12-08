import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import Layout from './components/Layout';
import ProtectedRoute from './components/ProtectedRoute';
import OverviewPage from './pages/OverviewPage';
import CampaignsPage from './pages/CampaignsPage';
import AccountsPage from './pages/AccountsPage';
import LeadsPage from './pages/LeadsPage';
import ChannelsPage from './pages/ChannelsPage';
import FunnelPage from './pages/FunnelPage';
import PipelinePage from './pages/PipelinePage';
import DataQualityPage from './pages/DataQualityPage';
import ProfilePage from './pages/ProfilePage';
import LoginPage from './pages/LoginPage';
import SignupPage from './pages/SignupPage';
import ForgotPasswordPage from './pages/ForgotPasswordPage';
import ResetPasswordPage from './pages/ResetPasswordPage';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/signup" element={<SignupPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />

        <Route element={<ProtectedRoute />}>
          <Route path="/" element={<Layout />}>
            <Route index element={<OverviewPage />} />
            <Route path="campaigns" element={<CampaignsPage />} />
            <Route path="accounts" element={<AccountsPage />} />
            <Route path="leads" element={<LeadsPage />} />
            <Route path="channels" element={<ChannelsPage />} />
            <Route path="funnel" element={<FunnelPage />} />
            <Route path="pipeline" element={<PipelinePage />} />
            <Route path="data-quality" element={<DataQualityPage />} />
            <Route path="profile" element={<ProfilePage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Route>

        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
