import { FormEvent, useState } from "react";
import { ApiError, Permission, Share, api } from "../api/client";

interface SharePanelProps {
  shares: Share[];
  onRefresh: () => Promise<void>;
}

export function SharePanel({ shares, onRefresh }: SharePanelProps) {
  const [email, setEmail] = useState("");
  const [permission, setPermission] = useState<Permission>("read");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleInvite(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await api.createShare({ email, permission });
      setEmail("");
      setPermission("read");
      await onRefresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to share inventory");
    } finally {
      setBusy(false);
    }
  }

  async function handlePermissionChange(shareId: number, nextPerm: Permission) {
    setError(null);
    try {
      await api.updateShare(shareId, { permission: nextPerm });
      await onRefresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update permission");
    }
  }

  async function handleRevoke(shareId: number) {
    setError(null);
    try {
      await api.deleteShare(shareId);
      await onRefresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to revoke share");
    }
  }

  return (
    <div className="card stack">
      <div className="row-between">
        <h3 style={{ margin: 0, fontSize: "1rem" }}>Sharing Access</h3>
        <span className="muted">Owner controls</span>
      </div>

      {error && <div className="alert-error" style={{ marginBottom: 0 }}>{error}</div>}

      <form className="row" onSubmit={handleInvite}>
        <input
          type="email"
          placeholder="User email to invite"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
          style={{ flex: 1, minWidth: "180px" }}
        />
        <select
          value={permission}
          onChange={(e) => setPermission(e.target.value as Permission)}
        >
          <option value="read">Read</option>
          <option value="edit">Edit</option>
        </select>
        <button className="btn btn-primary" type="submit" disabled={busy}>
          Share
        </button>
      </form>

      {shares.length === 0 ? (
        <p className="muted" style={{ margin: 0 }}>
          Not shared with anyone yet.
        </p>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th>User</th>
              <th>Permission</th>
              <th style={{ width: "90px" }}>Action</th>
            </tr>
          </thead>
          <tbody>
            {shares.map((s) => (
              <tr key={s.share_id}>
                <td>{s.email}</td>
                <td>
                  <select
                    value={s.permission}
                    onChange={(e) =>
                      handlePermissionChange(s.share_id, e.target.value as Permission)
                    }
                  >
                    <option value="read">read</option>
                    <option value="edit">edit</option>
                  </select>
                </td>
                <td>
                  <button
                    type="button"
                    className="btn btn-sm btn-danger"
                    onClick={() => handleRevoke(s.share_id)}
                  >
                    Revoke
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
