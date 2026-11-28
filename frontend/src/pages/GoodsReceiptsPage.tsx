import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Plus } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import type { GoodsReceipt, PurchaseOrder } from '../types/api';

export const GoodsReceiptsPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { pushToast } = useToast();
  const [grns, setGrns] = useState<GoodsReceipt[]>([]);
  const [detail, setDetail] = useState<GoodsReceipt | null>(null);
  const [pos, setPos] = useState<PurchaseOrder[]>([]);
  const [selectedPo, setSelectedPo] = useState<PurchaseOrder | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [poId, setPoId] = useState('');
  const [poItemId, setPoItemId] = useState('');
  const [qty, setQty] = useState('1');
  const [receiptDate, setReceiptDate] = useState(new Date().toISOString().slice(0, 10));

  const loadList = async () => {
    try {
      const r = await api.get('/goods-receipts?page_size=50');
      setGrns(r.data.data);
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  useEffect(() => {
    if (id) {
      api.get(`/goods-receipts/${id}`).then((r) => setDetail(r.data.data)).catch((e) => pushToast(extractErrorMessage(e), 'error'));
    } else {
      setDetail(null);
      loadList();
    }
  }, [id]);

  useEffect(() => {
    if (showCreate) api.get('/purchase-orders?page_size=100').then((r) => setPos(r.data.data));
  }, [showCreate]);

  useEffect(() => {
    if (poId) {
      api.get(`/purchase-orders/${poId}`).then((r) => {
        const po: PurchaseOrder = r.data.data;
        setSelectedPo(po);
        if (po.items && po.items.length > 0) setPoItemId(String(po.items[0].id));
      });
    }
  }, [poId]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post('/goods-receipts', {
        po_id: Number(poId),
        receipt_date: receiptDate,
        items: [{ po_item_id: Number(poItemId), received_quantity: qty }],
      });
      pushToast('Goods receipt recorded & open invoices re-reconciled', 'success');
      setShowCreate(false);
      loadList();
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  if (detail) {
    return (
      <div className="space-y-6">
        <div>
          <Link to="/goods-receipts" className="text-xs text-brand-600 hover:underline">← Back to Goods Receipts</Link>
          <h1 className="text-2xl font-bold text-slate-900 mt-1">{detail.grn_number}</h1>
          <p className="text-sm text-slate-500">PO ID: {detail.po_id} · Receipt Date: {detail.receipt_date}</p>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
              <tr>
                <th className="px-4 py-3">PO Item ID</th>
                <th className="px-4 py-3">Description</th>
                <th className="px-4 py-3 text-right">Received Quantity</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {detail.items?.map((it) => (
                <tr key={it.id}>
                  <td className="px-4 py-3">{it.po_item_id}</td>
                  <td className="px-4 py-3 font-medium">{it.product_description}</td>
                  <td className="px-4 py-3 text-right tabular-nums font-medium">{it.received_quantity}</td>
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
          <h1 className="text-2xl font-bold text-slate-900">Goods Receipts (GRN)</h1>
          <p className="text-sm text-slate-500">Record partial or full deliveries against purchase orders</p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate(true)}
          className="inline-flex items-center gap-2 rounded-lg bg-brand-600 hover:bg-brand-700 text-white px-4 py-2 text-sm font-medium"
        >
          <Plus className="h-4 w-4" /> Record GRN
        </button>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
            <tr>
              <th className="px-4 py-3">GRN #</th>
              <th className="px-4 py-3">PO ID</th>
              <th className="px-4 py-3">Receipt Date</th>
              <th className="px-4 py-3">Notes</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {grns.map((g) => (
              <tr key={g.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-medium">
                  <Link to={`/goods-receipts/${g.id}`} className="text-brand-600 hover:underline">{g.grn_number}</Link>
                </td>
                <td className="px-4 py-3">
                  <Link to={`/purchase-orders/${g.po_id}`} className="text-slate-700 hover:underline">PO #{g.po_id}</Link>
                </td>
                <td className="px-4 py-3 text-slate-600">{g.receipt_date}</td>
                <td className="px-4 py-3 text-slate-500">{g.notes || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {showCreate && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <form onSubmit={handleCreate} className="bg-white rounded-xl max-w-md w-full p-6 space-y-3">
            <h2 className="text-lg font-bold">Record Goods Receipt</h2>
            <select required value={poId} onChange={(e) => setPoId(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
              <option value="">Select Purchase Order</option>
              {pos.map((p) => <option key={p.id} value={p.id}>{p.po_number} ({p.vendor_name})</option>)}
            </select>
            {selectedPo?.items && (
              <select required value={poItemId} onChange={(e) => setPoItemId(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                {selectedPo.items.map((it) => (
                  <option key={it.id} value={it.id}>
                    {it.description} (Ordered: {it.ordered_quantity}, Received: {it.received_qty})
                  </option>
                ))}
              </select>
            )}
            <input type="date" required value={receiptDate} onChange={(e) => setReceiptDate(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            <input required placeholder="Received Quantity" value={qty} onChange={(e) => setQty(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setShowCreate(false)} className="px-4 py-2 rounded-lg border text-sm">Cancel</button>
              <button type="submit" className="px-4 py-2 rounded-lg bg-brand-600 text-white text-sm font-medium">Save GRN</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
