import { useState, type FormEvent } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { ShieldCheck, Lock, AlertCircle } from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import { ApiError } from '@/lib/api';
import { BrandLogo } from '@/components/BrandLogo';
import { Button, Input, Label } from '@/components/ui';

export function LoginPage() {
  const { login, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: { pathname?: string } } | null)?.from?.pathname || '/';

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (isAuthenticated) {
    return <Navigate to={from} replace />;
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!email.trim() || !password) {
      setError('Please enter both your email address and password.');
      return;
    }
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      navigate(from, { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError('Sign-in failed. Please try again.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-2 bg-slate-50">
      {/* Left Enterprise Brand Panel */}
      <div className="hidden lg:flex flex-col justify-between bg-navy-900 text-white p-12">
        <BrandLogo light />
        <div className="max-w-md space-y-6">
          <h1 className="text-3xl font-semibold leading-tight tracking-tight">
            Intelligent Procurement.
            <br />
            <span className="text-emerald-400">Controlled Spending.</span>
          </h1>
          <p className="text-sm text-slate-300 leading-relaxed">
            Compare vendor quotations side-by-side, enforce deterministic department budgets,
            and approve purchase requests with a complete audit trail — connected to your
            external Claude account via remote MCP.
          </p>
          <div className="space-y-3 pt-2 border-t border-white/10">
            <div className="flex items-start gap-3">
              <ShieldCheck className="h-5 w-5 text-emerald-400 shrink-0 mt-0.5" />
              <div>
                <p className="text-sm font-medium">Human-in-the-loop approvals</p>
                <p className="text-xs text-slate-400">
                  Claude creates draft requests only. Budget deductions and purchase orders require manager approval.
                </p>
              </div>
            </div>
            <div className="flex items-start gap-3">
              <Lock className="h-5 w-5 text-emerald-400 shrink-0 mt-0.5" />
              <div>
                <p className="text-sm font-medium">Transaction-safe budget controls</p>
                <p className="text-xs text-slate-400">
                  Exact integer minor-unit calculations and PostgreSQL row-level locking prevent overspending.
                </p>
              </div>
            </div>
          </div>
        </div>
        <p className="text-xs text-slate-500">
          SpendPilot · Deterministic Procurement Platform
        </p>
      </div>

      {/* Right Login Form */}
      <div className="flex flex-col items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-sm">
          <div className="lg:hidden mb-8 flex justify-center">
            <BrandLogo />
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-7 shadow-sm">
            <div className="mb-6">
              <h2 className="text-xl font-semibold text-slate-900">Sign in to SpendPilot</h2>
              <p className="text-xs text-slate-500 mt-1">
                Use your organization account to review requests and manage budgets.
              </p>
            </div>

            {error && (
              <div
                role="alert"
                className="mb-4 flex items-start gap-2 rounded-md border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-800"
              >
                <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <Label htmlFor="email" required>
                  Work Email
                </Label>
                <Input
                  id="email"
                  type="email"
                  autoComplete="email"
                  placeholder="manager@spendpilot.demo"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  disabled={submitting}
                  required
                />
              </div>

              <div>
                <Label htmlFor="password" required>
                  Password
                </Label>
                <Input
                  id="password"
                  type="password"
                  autoComplete="current-password"
                  placeholder="Enter your password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  disabled={submitting}
                  required
                />
              </div>

              <Button type="submit" className="w-full" loading={submitting}>
                {submitting ? 'Signing in…' : 'Sign in'}
              </Button>
            </form>
          </div>

          <p className="mt-4 text-center text-[11px] text-slate-500">
            Session authenticated securely via SpendPilot JWT API. If the backend is waking up on
            Render free tier, sign-in may take a few seconds.
          </p>
        </div>
      </div>
    </div>
  );
}
