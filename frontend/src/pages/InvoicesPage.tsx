import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Plus, Search } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import { Money } from '../components/Money';
import { StatusBadge } from '../components/StatusBadge';
import { useToast } from '../context/ToastContext';
import type { Invoice, PurchaseOrder, Vendor } from '../types/api';

export const InvoicesPage: React.FC = () => {
  const { pushToast } = useToast();
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState('');
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);

  // Form state
  const [vendors, setVendors] = useState<Vendor[]>([]);
  const [pos, setPos] = useState<PurchaseOrder[]>([]);
  const [selectedPoDetail, setSelectedPoDetail] = useState<PurchaseOrder | null>(null);
  const [invoiceNumber, setInvoiceNumber] = useState('');
  const [vendorId, setVendorId] = useState('');
  const [poId, setPoId] = useState('');
  const [invoiceDate, setInvoiceDate] = useState(new Date().toISOString().slice(0, 10));
  const [taxAmount, setTaxAmount] = useState('0.00');
  const [linePoItemId, setLinePoItemId] = useState('');
  const [lineDesc, setLineDesc] = useState('');
  const [lineQty, setLineQty] = useState('1');
  const [linePrice, setLinePrice] = useState('0.00');

  const fetchInvoices = async () => {
    setLoading(true);
    try {
      const resp = await api.get('/invoices', {
        params: { page, page_size: 20, status: status || undefined, search: search || undefined },
      });
      setInvoices(resp.data.data);
      setTotal(resp.data.meta.total);
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchInvoices();
  }, [page, status]);

  useEffect(() => {
    if (showCreate) {
      api.get('/vendors?page_size=100').then((r) => setVendors(r.data.data));
      api.get('/purchase-orders?page_size=100').then((r) => setPos(r.data.data));
    }
  }, [showCreate]);

  useEffect(() => {
    if (poId) {
      api.get(`/purchase-orders/${poId}`).then((r) => {
        const po: PurchaseOrder = r.data.data;
        setSelectedPoDetail(po);
        if (!vendorId) setVendorId(String(po.vendor_id));
        if (po.items && po.items.length > 0) {
          const first = po.items[0];
          setLinePoItemId(String(first.id));
          setLineDesc(first.description);
          setLineQty(first.ordered_quantity);
          setLinePrice(first.unit_price);
        }
      });
    } else {
      setSelectedPoDetail(null);
    }
  }, [poId]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    const qtyNum = Number(lineQty);
    const priceNum = Number(linePrice);
    const lineTotal = (qtyNum * priceNum).toFixed(2);
    const taxNum = Number(taxAmount || 0);
    const totalAmt = (Number(lineTotal) + taxNum).toFixed(2);

    try {
      await api.post('/invoices', {
        invoice_number: invoiceNumber,
        vendor_id: Number(vendorId),
        po_id: Number(poId),
        invoice_date: invoiceDate,
        subtotal: lineTotal,
        tax_amount: taxNum.toFixed(2),
        total_amount: totalAmt,
        items: [
          {
            line_no: 1,
            po_item_id: linePoItemId ? Number(linePoItemId) : null,
            description: lineDesc,
            quantity: lineQty,
            unit_price: linePrice,
            line_total: lineTotal,
          },
        ],
      });
      pushToast('Invoice created and reconciled', 'success');
      setShowCreate(false);
      setInvoiceNumber('');
      fetchInvoices();
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Invoices</h1>
          <p className="text-sm text-slate-500">Supplier invoices and 3-way reconciliation status</p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate(true)}
          className="inline-flex items-center gap-2 rounded-lg bg-brand-600 hover:bg-brand-700 text-white px-4 py-2 text-sm font-medium"
        >
          <Plus className="h-4 w-4" /> Create Invoice
        </button>
      </div>

      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            placeholder="Search invoice #, vendor, or PO #..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && fetchInvoices()}
            className="w-full rounded-lg border border-slate-300 bg-white pl-9 pr-3 py-2 text-sm"
          />
        </div>
        <select
          value={status}
          onChange={(e) => {
            setStatus(e.target.value);
            setPage(1);
          }}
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

      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3 font-medium">Invoice #</th>
                <th className="px-4 py-3 font-medium">Vendor</th>
                <th className="px-4 py-3 font-medium">PO #</th>
                <th className="px-4 py-3 font-medium">Date</th>
                <th className="px-4 py-3 font-medium text-right">Total</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Discrepancies</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                    Loading invoices...
                  </td>
                </tr>
              ) : invoices.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                    No invoices found.
                  </td>
                </tr>
              ) : (
                invoices.map((inv) => (
                  <tr key={inv.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-medium">
                      <Link to={`/invoices/${inv.id}`} className="text-brand-600 hover:underline">
                        {inv.invoice_number}
                      </Link>
                    </td>
                    <td className="px-4 py-3 text-slate-700">{inv.vendor_name}</td>
                    <td className="px-4 py-3 text-slate-600">{inv.po_number}</td>
                    <td className="px-4 py-3 text-slate-600">{inv.invoice_date}</td>
                    <td className="px-4 py-3 text-right font-medium">
                      <Money value={inv.total_amount} />
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={inv.status} />
                    </td>
                    <td className="px-4 py-3 text-xs">
                      {inv.open_critical_count > 0 && (
                        <span className="text-rose-700 font-semibold mr-2">
                          {inv.open_critical_count} Critical
                        </span>
                      )}
                      {inv.open_warning_count > 0 && (
                        <span className="text-amber-700 font-semibold">
                          {inv.open_warning_count} Warning
                        </span>
                      )}
                      {inv.open_critical_count === 0 && inv.open_warning_count === 0 && (
                        <span className="text-slate-400">None</span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        <div className="px-4 py-3 border-t border-slate-200 flex items-center justify-between text-xs text-slate-500">
          <span>Total: {total} invoices</span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="px-2.5 py-1 rounded border border-slate-300 disabled:opacity-40"
            >
              Prev
            </button>
            <button
              type="button"
              disabled={page * 20 >= total}
              onClick={() => setPage((p) => p + 1)}
              className="px-2.5 py-1 rounded border border-slate-300 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      </div>

      {showCreate && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-lg w-full p-6 space-y-4">
            <h2 className="text-lg font-bold text-slate-900">Create Supplier Invoice</h2>
            <form onSubmit={handleCreate} className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Invoice #</label>
                  <input
                    required
                    value={invoiceNumber}
                    onChange={(e) => setInvoiceNumber(e.target.value)}
                    placeholder="INV-201"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Invoice Date</label>
                  <input
                    type="date"
                    required
                    value={invoiceDate}
                    onChange={(e) => setInvoiceDate(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Purchase Order</label>
                  <select
                    required
                    value={poId}
                    onChange={(e) => setPoId(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  >
                    <option value="">Select PO</option>
                    {pos.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.po_number} ({p.vendor_name})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Vendor</label>
                  <select
                    required
                    value={vendorId}
                    onChange={(e) => setVendorId(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  >
                    <option value="">Select Vendor</option>
                    {vendors.map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {selectedPoDetail?.items && (
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">PO Line Item</label>
                  <select
                    value={linePoItemId}
                    onChange={(e) => {
                      setLinePoItemId(e.target.value);
                      const found = selectedPoDetail.items?.find((i) => String(i.id) === e.target.value);
                      if (found) {
                        setLineDesc(found.description);
                        setLinePrice(found.unit_price);
                      }
                    }}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  >
                    {selectedPoDetail.items.map((it) => (
                      <option key={it.id} value={it.id}>
                        Line {it.line_no}: {it.description}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Description</label>
                <input
                  required
                  value={lineDesc}
                  onChange={(e) => setLineDesc(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Quantity</label>
                  <input
                    required
                    value={lineQty}
                    onChange={(e) => setLineQty(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Unit Price</label>
                  <input
                    required
                    value={linePrice}
                    onChange={(e) => setLinePrice(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Tax Amount</label>
                  <input
                    value={taxAmount}
                    onChange={(e) => setTaxAmount(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreate(false)}
                  className="px-4 py-2 rounded-lg border border-slate-300 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-lg bg-brand-600 text-white text-sm font-medium"
                >
                  Create &amp; Reconcile
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
