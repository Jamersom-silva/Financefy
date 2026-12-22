import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import ProtectedRoute from "./ProtectedRoute";

// =====================================================
// 🔹 Páginas públicas
// =====================================================
const Home = lazy(() => import("../pages/Home"));
const Login = lazy(() => import("../pages/Login"));
const Register = lazy(() => import("../pages/Register"));
const ResourcesPage = lazy(() => import("../pages/ResourcesPage"));
const PlansPage = lazy(() => import("../pages/PlansPage"));
const ContactPage = lazy(() => import("../pages/ContactPage"));
const DemoPage = lazy(() => import("../pages/DemoPage"));
const HelpPage = lazy(() => import("../pages/HelpPage"));

// 🔹 Páginas informativas
const AboutPage = lazy(() => import("../pages/AboutPage"));
const PrivacyPolicyPage = lazy(() => import("../pages/PrivacyPolicyPage"));

// =====================================================
// 🔹 Layout e páginas privadas
// =====================================================
import DashboardLayout from "../layouts/DashboardLayout";
const DashboardHome = lazy(() => import("../pages/Dashboard/Index"));
const Accounts = lazy(() => import("../pages/Dashboard/Accounts"));
const Categories = lazy(() => import("../pages/Dashboard/Categories"));
const Transactions = lazy(() => import("../pages/Dashboard/Transactions"));
const Attachments = lazy(() => import("../pages/Dashboard/Attachments"));
const Books = lazy(() => import("../pages/Books"));

// =====================================================
// 🔹 Páginas educacionais
// =====================================================
const TipsPage = lazy(() => import("../pages/TipsPage"));
const GoalsPage = lazy(() => import("../pages/GoalsPage"));
const PlanningPage = lazy(() => import("../pages/PlanningPage"));

export default function AppRoutes() {
  return (
    <BrowserRouter>
      <Suspense fallback={<p role="status" className="p-6 text-center">Carregando...</p>}>
      <Routes>
        {/* 🔹 Rotas públicas */}
        <Route path="/" element={<Home />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/resources" element={<ResourcesPage />} />
        <Route path="/plans" element={<PlansPage />} />
        <Route path="/contact" element={<ContactPage />} />
        <Route path="/demo" element={<DemoPage />} />
        <Route path="/help" element={<HelpPage />} />

        {/* 🔹 Páginas institucionais */}
        <Route path="/about" element={<AboutPage />} />
        <Route path="/privacy" element={<PrivacyPolicyPage />} />

        {/* 🔹 Dashboard (privado) */}
        <Route
          path="/dashboard"
          element={
            <ProtectedRoute>
              <DashboardLayout />
            </ProtectedRoute>
          }
        >
          <Route index element={<DashboardHome />} />
          <Route path="accounts" element={<Accounts />} />
          <Route path="categories" element={<Categories />} />
          <Route path="transactions" element={<Transactions />} />
          <Route path="attachments" element={<Attachments />} />
        </Route>

        {/* 🔹 Educacional */}
        <Route path="/tips" element={<TipsPage />} />
        <Route path="/goals" element={<GoalsPage />} />
        <Route path="/planning" element={<PlanningPage />} />
        <Route path="/books" element={<Books />} />

        {/* 🔹 Fallback */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      </Suspense>
    </BrowserRouter>
  );
}
