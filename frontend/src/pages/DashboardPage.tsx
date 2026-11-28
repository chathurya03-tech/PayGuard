import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import api, { extractErrorMessage } from '../api/client';
import { formatINR, Money } from '../components/Money';
import { StatusBadge } from '../components/StatusBadge';
import type { DashboardSummary, Vendor } from '../types/api';

const PIE_COLORS = ['#6366f1', '#f59e0b', '#ef4444', '#10b981', '#0ea5e9'];

export const DashboardPage: React.FC = () => {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [vendorSpend, setVendorSpend] = useState<any[]>([]);
  const [monthlyTrends, setMonthlyTrends] = useState<any[]>([]);
  const [distribution, setDistribution] = useState<any[]>([]);
  const [recentActivity, setRecentActivity] = useState<any[]>([]);
  const [vendors, setVendors] = useState<Vendor[]>([]);
  const [vendorId, setVendorId] = useState<string>('');
  const [status, setStatus] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    api.get('/vendors?page_size=100').then((r) => setVendors(r.data.data)).catch(() => {});
  }, []);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      setError('');
      try {
        const params: Record<string, string> = {};
        if (vendorId) params.vendor_id = vendorId;
        if (status) params.status = status;

        const [sumR, spendR, trendR, distR, actR] = await Promise.all([
          api.get('/dashboard/summary', { params }),
          api.get('/dashboard/vendor-spend', { params }),
          api.get('/dashboard/monthly-trends', { params }),
          api.get('/dashboard/discrepancy-distribution', { params }),
          api.get('/dashboard/recent-activity?limit=10'),
        ]);
        setSummary(sumR.data.data);
        setVendorSpend(spendR.data.data.map((v: any) => ({ ...v, spendNum: Number(v.spend) })));
        setMonthlyTrends(trendR.data.data.map((m: any) => ({ ...m, valueNum: Number(m.invoice_value) })));
        setDistribution(distR.data.data.map((d: any) => ({ ...d, amountNum: Number(d.amount) })));
        setRecentActivity(actR.data.data);
      } catch (err) {
        setError(extractErrorMessage(err));
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [vendorId, status]);

  if (loading && !summary) {
    return <div className="py-12 text-center text-slate-500">Loading dashboard metrics...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Executive Dashboard</h1>
          <p className="text-sm text-slate-500">Real-time PostgreSQL reconciliation &amp; exception analytics</p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            value={vendorId}
            onChange={(e) => setVendorId(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All Vendors</option>
            {vendors.map((v) => (
              <option key={v.id} value={v.id}>{v.name}</option>
            ))}
          </select>

          <select
            value={status}
            onChange={(e) => setStatus(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All Statuses</option>
            <option value="PENDING">PENDING</option>
            <option value="MATCHED">MATCHED</option>
            <option value="FLAGGED">FLAGGED</option>
            <option value="APPROVED">APPROVED</option>
            <option value="REJECTED">REJECTED</option>
          </select>
        </div>
      </div>

      {error && (
        <div className="rounded-lg bg-rose-50 border border-rose-200 p-4 text-sm text-rose-700">{error}</div>
      )}

      {summary && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white rounded-xl border border-slate-200 p-5">
              <div className="text-xs font-medium uppercase tracking-wider text-slate-500">Total Invoice Value</div>
              <div className="mt-2 text-2xl font-bold text-slate-900"><Money value={summary.total_invoice_value} /></div>
              <div className="mt-1 text-xs text-slate-500">{summary.total_invoices} total invoices</div>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-5">
              <div className="text-xs font-medium uppercase tracking-wider text-slate-500">Open Discrepancy Value</div>
              <div className="mt-2 text-2xl font-bold text-rose-600"><Money value={summary.open_discrepancy_value} /></div>
              <div className="mt-1 text-xs text-slate-500">{summary.flagged_count} flagged invoices</div>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-5">
              <div className="text-xs font-medium uppercase tracking-wider text-slate-500">Outstanding Approvals</div>
              <div className="mt-2 text-2xl font-bold text-amber-600">{summary.outstanding_approvals}</div>
              <div className="mt-1 text-xs text-slate-500">{summary.matched_count} matched · {summary.flagged_count} flagged</div>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-5">
              <div className="text-xs font-medium uppercase tracking-wider text-slate-500">Approved Invoices</div>
              <div className="mt-2 text-2xl font-bold text-emerald-600">{summary.approved_count}</div>
              <div className="mt-1 text-xs text-slate-500">{summary.pending_count} pending · {summary.rejected_count} rejected</div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white rounded-xl border border-slate-200 p-5">
              <h2 className="text-sm font-semibold text-slate-900 mb-4">Vendor Spending Overview</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={vendorSpend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="vendor_name" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(val: any) => formatINR(val)} />
                    <Bar dataKey="spendNum" name="Spend" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white rounded-xl border border-slate-200 p-5">
              <h2 className="text-sm font-semibold text-slate-900 mb-4">Monthly Invoice Trends</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={monthlyTrends}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(val: any) => formatINR(val)} />
                    <Legend />
                    <Line type="monotone" dataKey="valueNum" name="Invoice Value" stroke="#4f46e5" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="bg-white rounded-xl border border-slate-200 p-5">
              <h2 className="text-sm font-semibold text-slate-900 mb-4">Discrepancy Distribution</h2>
              {distribution.length === 0 ? (
                <div className="h-56 flex items-center justify-center text-sm text-slate-400">No active discrepancies</div>
              ) : (
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie data={distribution} dataKey="count" nameKey="kind" cx="50%" cy="50%" outerRadius={75} label>
                        {distribution.map((_, idx) => (
                          <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-5">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-sm font-semibold text-slate-900">Recent Audit Activity</h2>
                <Link to="/exceptions" className="text-xs font-medium text-brand-600 hover:underline">View Exceptions →</Link>
              </div>
              <div className="divide-y divide-slate-100">
                {recentActivity.map((act) => (
                  <div key={act.id} className="py-2.5 flex items-center justify-between text-sm">
                    <div className="flex items-center gap-2.5">
                      <StatusBadge status={act.action} />
                      <span className="text-slate-700">{act.entity_type} #{act.entity_id}</span>
                      {act.actor_name && <span className="text-xs text-slate-400">by {act.actor_name}</span>}
                    </div>
                    <span className="text-xs text-slate-400">{new Date(act.created_at).toLocaleString()}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
