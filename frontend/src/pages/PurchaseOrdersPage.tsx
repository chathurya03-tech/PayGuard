import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Plus } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import { Money } from '../components/Money';
import { StatusBadge } from '../components/StatusBadge';
import { useToast } from '../context/ToastContext';
import type { PurchaseOrder, Vendor } from '../types/api';

export const PurchaseOrdersPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { pushToast } = useToast();
  const [pos, setPos] = useState<PurchaseOrder[]>([]);
  const [detail, setDetail] = useState<PurchaseOrder | null>(null);
  const [vendors, setVendors] = useState<Vendor[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [vendorId, setVendorId] = useState('');
  const [orderDate, setOrderDate] = useState(new Date().toISOString().slice(0, 10));
  const [desc, setDesc] = useState('');
  const [qty, setQty] = useState('10');
  const [price, setPrice] = useState('1000.00');

  const loadList = async () => {
    try {
      const r = await api.get('/purchase-orders?page_size=50');
      setPos(r.data.data);
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  useEffect(() => {
    if (id) {
      api.get(`/purchase-orders/${id}`).then((r) => setDetail(r.data.data)).catch((e) => pushToast(extractErrorMessage(e), 'error'));
    } else {
      setDetail(null);
      loadList();
    }
  }, [id]);

  useEffect(() => {
    if (showCreate) api.get('/vendors?page_size=100').then((r) => setVendors(r.data.data));
  }, [showCreate]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post('/purchase-orders', {
        vendor_id: Number(vendorId),
        order_date: orderDate,
        items: [{ line_no: 1, description: desc, ordered_quantity: qty, unit_price: price }],
      });
      pushToast('Purchase Order created', 'success');
      setShowCreate(false);
      setDesc('');
      loadList();
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  if (detail) {
    return (
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <Link to="/purchase-orders" className="text-xs text-brand-600 hover:underline">← Back to Purchase Orders</Link>
            <div className="flex items-center gap-3 mt-1">
              <h1 className="text-2xl font-bold text-slate-900">{detail.po_number}</h1>
              <StatusBadge status={detail.status} />
            </div>
            <p className="text-sm text-slate-500">Vendor: {detail.vendor_name} · Order Date: {detail.order_date}</p>
          </div>
          <div className="text-right">
            <div className="text-xs text-slate-500 uppercase">Total Amount</div>
            <div className="text-xl font-bold"><Money value={detail.total_amount} /></div>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
              <tr>
                <th className="px-4 py-3">#</th>
                <th className="px-4 py-3">Description</th>
                <th className="px-4 py-3 text-right">Ordered</th>
                <th className="px-4 py-3 text-right">Received</th>
                <th className="px-4 py-3 text-right">Invoiced</th>
                <th className="px-4 py-3 text-right">Unit Price</th>
                <th className="px-4 py-3 text-right">Line Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {detail.items?.map((it) => (
                <tr key={it.id}>
                  <td className="px-4 py-3">{it.line_no}</td>
                  <td className="px-4 py-3 font-medium">{it.description}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{it.ordered_quantity}</td>
                  <td className="px-4 py-3 text-right tabular-nums text-emerald-700 font-medium">{it.received_qty}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{it.invoiced_qty}</td>
                  <td className="px-4 py-3 text-right"><Money value={it.unit_price} /></td>
                  <td className="px-4 py-3 text-right font-medium"><Money value={it.line_total} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Purchase Orders</h1>
          <p className="text-sm text-slate-500">Manage approved purchase orders and fulfillment progress</p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate(true)}
          className="inline-flex items-center gap-2 rounded-lg bg-brand-600 hover:bg-brand-700 text-white px-4 py-2 text-sm font-medium"
        >
          <Plus className="h-4 w-4" /> Create PO
        </button>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
            <tr>
              <th className="px-4 py-3">PO #</th>
              <th className="px-4 py-3">Vendor</th>
              <th className="px-4 py-3">Order Date</th>
              <th className="px-4 py-3 text-right">Total</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {pos.map((po) => (
              <tr key={po.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-medium">
                  <Link to={`/purchase-orders/${po.id}`} className="text-brand-600 hover:underline">{po.po_number}</Link>
                </td>
                <td className="px-4 py-3">{po.vendor_name}</td>
                <td className="px-4 py-3 text-slate-600">{po.order_date}</td>
                <td className="px-4 py-3 text-right font-medium"><Money value={po.total_amount} /></td>
                <td className="px-4 py-3"><StatusBadge status={po.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {showCreate && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <form onSubmit={handleCreate} className="bg-white rounded-xl max-w-md w-full p-6 space-y-3">
            <h2 className="text-lg font-bold">Create Purchase Order</h2>
            <select required value={vendorId} onChange={(e) => setVendorId(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
              <option value="">Select Vendor</option>
              {vendors.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
            </select>
            <input type="date" required value={orderDate} onChange={(e) => setOrderDate(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            <input required placeholder="Item description" value={desc} onChange={(e) => setDesc(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            <div className="grid grid-cols-2 gap-3">
              <input required placeholder="Quantity" value={qty} onChange={(e) => setQty(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              <input required placeholder="Unit price" value={price} onChange={(e) => setPrice(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setShowCreate(false)} className="px-4 py-2 rounded-lg border text-sm">Cancel</button>
              <button type="submit" className="px-4 py-2 rounded-lg bg-brand-600 text-white text-sm font-medium">Create PO</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
