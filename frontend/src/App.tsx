import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  ApiError,
  Category,
  Inventory,
  Item,
  QuantityUnit,
  Share,
  User,
  api,
  getStoredRefreshToken,
} from "./api/client";
import { AuthView } from "./components/AuthView";
import { SharePanel } from "./components/SharePanel";

const UNIT_OPTIONS: Array<{ value: QuantityUnit; label: string }> = [
  { value: "count", label: "Objects (count)" },
  { value: "kg", label: "kg" },
  { value: "g", label: "g" },
  { value: "ml", label: "ml" },
  { value: "l", label: "l" },
];

function formatQuantity(quantity: number, unit: QuantityUnit): string {
  if (unit === "count") {
    return `${quantity} ${quantity === 1 ? "object" : "objects"}`;
  }
  return `${quantity} ${unit}`;
}

function getShareLabel(share: Share): string {
  return share.custom_name?.trim() || `Shared Inventory #${share.inventory_id}`;
}

interface ActiveInventoryTarget {
  inventoryId: number;
  label: string;
  role: "owner" | "edit" | "read";
}

export function App() {
  const [booting, setBooting] = useState(true);
  const [user, setUser] = useState<User | null>(null);
  const [myInventory, setMyInventory] = useState<Inventory | null>(null);
  const [ownedShares, setOwnedShares] = useState<Share[]>([]);
  const [receivedShares, setReceivedShares] = useState<Share[]>([]);
  const [activeTarget, setActiveTarget] = useState<ActiveInventoryTarget | null>(null);

  const [categories, setCategories] = useState<Category[]>([]);
  const [selectedCategoryId, setSelectedCategoryId] = useState<number | null>(null);
  const [items, setItems] = useState<Item[]>([]);
  const [itemsTotal, setItemsTotal] = useState(0);
  const [itemPage, setItemPage] = useState(1);
  const [searchQuery, setSearchQuery] = useState("");
  const itemLimit = 20;

  const [error, setError] = useState<string | null>(null);

  // Category forms
  const [newCatName, setNewCatName] = useState("");
  const [newCatDesc, setNewCatDesc] = useState("");
  const [editingCatId, setEditingCatId] = useState<number | null>(null);
  const [editCatName, setEditCatName] = useState("");
  const [editCatDesc, setEditCatDesc] = useState("");

  // Item forms
  const [newItemName, setNewItemName] = useState("");
  const [newItemQty, setNewItemQty] = useState(0);
  const [newItemUnit, setNewItemUnit] = useState<QuantityUnit>("count");
  const [newItemComment, setNewItemComment] = useState("");
  const [editingItemId, setEditingItemId] = useState<number | null>(null);
  const [editItemName, setEditItemName] = useState("");
  const [editItemQty, setEditItemQty] = useState(0);
  const [editItemUnit, setEditItemUnit] = useState<QuantityUnit>("count");
  const [editItemComment, setEditItemComment] = useState("");
  const [editItemCategoryId, setEditItemCategoryId] = useState<number>(0);
  const [editItemVersion, setEditItemVersion] = useState<number>(1);

  // Shared inventory rename state
  const [renamingShareId, setRenamingShareId] = useState<number | null>(null);
  const [renameShareText, setRenameShareText] = useState("");

  const canEdit = activeTarget?.role === "owner" || activeTarget?.role === "edit";

  const loadWorkspace = useCallback(async () => {
    const [me, inv, owned, received] = await Promise.all([
      api.getMe(),
      api.getMyInventory(),
      api.listShares("owner"),
      api.listShares("recipient"),
    ]);
    setUser(me);
    setMyInventory(inv);
    setOwnedShares(owned.data);
    setReceivedShares(received.data);
    setActiveTarget((prev) => {
      if (prev) {
        if (prev.inventoryId === inv.inventory_id) {
          return { inventoryId: inv.inventory_id, label: "My Inventory", role: "owner" };
        }
        const match = received.data.find((s) => s.inventory_id === prev.inventoryId);
        if (match) {
          return {
            inventoryId: match.inventory_id,
            label: getShareLabel(match),
            role: match.permission,
          };
        }
      }
      return { inventoryId: inv.inventory_id, label: "My Inventory", role: "owner" };
    });
  }, []);

  const loadCategories = useCallback(async (inventoryId: number) => {
    const res = await api.listCategories(inventoryId, 1, 100);
    setCategories(res.data);
    setSelectedCategoryId((prev) => {
      if (prev && res.data.some((c) => c.category_id === prev)) {
        return prev;
      }
      return res.data[0]?.category_id ?? null;
    });
  }, []);

  const loadItems = useCallback(async (categoryId: number, page: number, q: string) => {
    const res = await api.listItems(categoryId, page, itemLimit, q);
    setItems(res.data);
    setItemsTotal(res.total);
  }, []);

  useEffect(() => {
    (async () => {
      if (!getStoredRefreshToken()) {
        setBooting(false);
        return;
      }
      try {
        await api.restoreSession();
        await loadWorkspace();
      } catch {
        setUser(null);
      } finally {
        setBooting(false);
      }
    })();
  }, [loadWorkspace]);

  useEffect(() => {
    if (!activeTarget) return;
    setError(null);
    setItemPage(1);
    loadCategories(activeTarget.inventoryId).catch((err) => {
      setError(err instanceof ApiError ? err.message : "Failed to load categories");
    });
  }, [activeTarget, loadCategories]);

  useEffect(() => {
    if (!selectedCategoryId) {
      setItems([]);
      setItemsTotal(0);
      return;
    }
    loadItems(selectedCategoryId, itemPage, searchQuery).catch((err) => {
      setError(err instanceof ApiError ? err.message : "Failed to load items");
    });
  }, [selectedCategoryId, itemPage, searchQuery, loadItems]);

  async function handleLogout() {
    await api.logout();
    setUser(null);
    setMyInventory(null);
    setActiveTarget(null);
    setCategories([]);
    setSelectedCategoryId(null);
    setItems([]);
  }

  async function handleCreateCategory(e: FormEvent) {
    e.preventDefault();
    if (!activeTarget) return;
    setError(null);
    try {
      const created = await api.createCategory(activeTarget.inventoryId, {
        category_name: newCatName,
        category_description: newCatDesc.trim() || null,
      });
      setNewCatName("");
      setNewCatDesc("");
      await loadCategories(activeTarget.inventoryId);
      setSelectedCategoryId(created.category_id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create category");
    }
  }

  async function handleSaveCategory(categoryId: number) {
    if (!activeTarget) return;
    setError(null);
    try {
      await api.updateCategory(categoryId, {
        category_name: editCatName,
        category_description: editCatDesc.trim() || null,
      });
      setEditingCatId(null);
      await loadCategories(activeTarget.inventoryId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update category");
    }
  }

  async function handleDeleteCategory(categoryId: number) {
    if (!activeTarget) return;
    setError(null);
    try {
      await api.deleteCategory(categoryId);
      await loadCategories(activeTarget.inventoryId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete category");
    }
  }

  async function handleCreateItem(e: FormEvent) {
    e.preventDefault();
    if (!selectedCategoryId) return;
    setError(null);
    try {
      await api.createItem(selectedCategoryId, {
        name: newItemName,
        quantity: Number(newItemQty),
        unit: newItemUnit,
        comment: newItemComment.trim() || null,
      });
      setNewItemName("");
      setNewItemQty(0);
      setNewItemUnit("count");
      setNewItemComment("");
      await loadItems(selectedCategoryId, itemPage, searchQuery);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to add item");
    }
  }

  function startEditItem(item: Item) {
    setEditingItemId(item.item_id);
    setEditItemName(item.name);
    setEditItemQty(item.quantity);
    setEditItemUnit(item.unit);
    setEditItemComment(item.comment ?? "");
    setEditItemCategoryId(item.category_id);
    setEditItemVersion(item.version);
  }

  async function handleSaveItem(itemId: number) {
    if (!selectedCategoryId) return;
    setError(null);
    try {
      await api.updateItem(itemId, {
        name: editItemName,
        quantity: Number(editItemQty),
        unit: editItemUnit,
        comment: editItemComment.trim() || null,
        category_id: editItemCategoryId,
        version: editItemVersion,
      });
      setEditingItemId(null);
      await loadItems(selectedCategoryId, itemPage, searchQuery);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update item");
    }
  }

  async function handleSaveShareName(share: Share) {
    setError(null);
    try {
      const updated = await api.renameShare(share.share_id, {
        custom_name: renameShareText.trim() || null,
      });
      setReceivedShares((prev) =>
        prev.map((s) => (s.share_id === updated.share_id ? updated : s))
      );
      setActiveTarget((prev) =>
        prev && prev.inventoryId === updated.inventory_id
          ? { ...prev, label: getShareLabel(updated) }
          : prev
      );
      setRenamingShareId(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to rename shared inventory");
    }
  }

  async function handleDeleteItem(itemId: number) {
    if (!selectedCategoryId) return;
    setError(null);
    try {
      await api.deleteItem(itemId);
      await loadItems(selectedCategoryId, itemPage, searchQuery);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete item");
    }
  }

  if (booting) {
    return (
      <div className="auth-shell">
        <p className="muted">Loading...</p>
      </div>
    );
  }

  if (!user) {
    return <AuthView onAuthenticated={loadWorkspace} />;
  }

  const totalPages = Math.max(1, Math.ceil(itemsTotal / itemLimit));
  const selectedCategory = categories.find((c) => c.category_id === selectedCategoryId) ?? null;

  return (
    <div>
      <header className="topbar">
        <div className="topbar-inner">
          <div className="row">
            <strong>Home Inventory</strong>
            {activeTarget && (
              <>
                <span className="muted">· {activeTarget.label}</span>
                <span className="badge">{activeTarget.role}</span>
              </>
            )}
          </div>
          <div className="row">
            <span className="muted">
              {user.fname} {user.lname} ({user.email})
            </span>
            <button type="button" className="btn btn-sm" onClick={handleLogout}>
              Log out
            </button>
          </div>
        </div>
      </header>

      <main className="layout">
        <aside className="stack">
          <div className="card stack">
            <h3 style={{ margin: 0, fontSize: "1rem" }}>Inventories</h3>
            {myInventory && (
              <div
                className={`list-item ${activeTarget?.inventoryId === myInventory.inventory_id ? "active" : ""}`}
                onClick={() =>
                  setActiveTarget({
                    inventoryId: myInventory.inventory_id,
                    label: "My Inventory",
                    role: "owner",
                  })
                }
              >
                <span>My Inventory</span>
                <span className="badge">owner</span>
              </div>
            )}
            {receivedShares.map((share) =>
              renamingShareId === share.share_id ? (
                <div key={share.share_id} className="card stack" style={{ padding: "0.6rem" }}>
                  <input
                    value={renameShareText}
                    onChange={(e) => setRenameShareText(e.target.value)}
                    placeholder={`Shared Inventory #${share.inventory_id}`}
                    maxLength={100}
                  />
                  <div className="row">
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={() => handleSaveShareName(share)}
                    >
                      Save
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={() => setRenamingShareId(null)}
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              ) : (
                <div
                  key={share.share_id}
                  className={`list-item ${activeTarget?.inventoryId === share.inventory_id ? "active" : ""}`}
                  onClick={() =>
                    setActiveTarget({
                      inventoryId: share.inventory_id,
                      label: getShareLabel(share),
                      role: share.permission,
                    })
                  }
                >
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontWeight: 500 }}>{getShareLabel(share)}</div>
                    <span className="badge">{share.permission}</span>
                  </div>
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={(e) => {
                      e.stopPropagation();
                      setRenamingShareId(share.share_id);
                      setRenameShareText(share.custom_name ?? "");
                    }}
                  >
                    Rename
                  </button>
                </div>
              )
            )}
          </div>

          <div className="card stack">
            <h3 style={{ margin: 0, fontSize: "1rem" }}>Categories</h3>

            {canEdit && (
              <form className="stack" onSubmit={handleCreateCategory}>
                <input
                  placeholder="New category name"
                  value={newCatName}
                  onChange={(e) => setNewCatName(e.target.value)}
                  required
                  maxLength={100}
                />
                <input
                  placeholder="Description (optional)"
                  value={newCatDesc}
                  onChange={(e) => setNewCatDesc(e.target.value)}
                  maxLength={500}
                />
                <button className="btn btn-primary btn-sm" type="submit">
                  Add Category
                </button>
              </form>
            )}

            {categories.length === 0 ? (
              <p className="muted" style={{ margin: 0 }}>
                No categories yet.
              </p>
            ) : (
              <div className="stack" style={{ gap: "0.45rem" }}>
                {categories.map((cat) =>
                  editingCatId === cat.category_id ? (
                    <div key={cat.category_id} className="card stack" style={{ padding: "0.6rem" }}>
                      <input
                        value={editCatName}
                        onChange={(e) => setEditCatName(e.target.value)}
                        maxLength={100}
                      />
                      <input
                        value={editCatDesc}
                        onChange={(e) => setEditCatDesc(e.target.value)}
                        placeholder="Description"
                        maxLength={500}
                      />
                      <div className="row">
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => handleSaveCategory(cat.category_id)}
                        >
                          Save
                        </button>
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() => setEditingCatId(null)}
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div
                      key={cat.category_id}
                      className={`list-item ${selectedCategoryId === cat.category_id ? "active" : ""}`}
                      onClick={() => {
                        setSelectedCategoryId(cat.category_id);
                        setItemPage(1);
                      }}
                    >
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontWeight: 500 }}>{cat.category_name}</div>
                        {cat.category_description && (
                          <div className="muted" style={{ fontSize: "0.8rem" }}>
                            {cat.category_description}
                          </div>
                        )}
                      </div>
                      {canEdit && (
                        <div className="row" onClick={(e) => e.stopPropagation()}>
                          <button
                            type="button"
                            className="btn btn-sm"
                            onClick={() => {
                              setEditingCatId(cat.category_id);
                              setEditCatName(cat.category_name);
                              setEditCatDesc(cat.category_description ?? "");
                            }}
                          >
                            Edit
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm btn-danger"
                            onClick={() => handleDeleteCategory(cat.category_id)}
                          >
                            Del
                          </button>
                        </div>
                      )}
                    </div>
                  )
                )}
              </div>
            )}
          </div>
        </aside>

        <section className="stack">
          {error && <div className="alert-error" style={{ marginBottom: 0 }}>{error}</div>}

          <div className="card stack">
            <div className="row-between">
              <div>
                <h2 style={{ margin: 0, fontSize: "1.15rem" }}>
                  {selectedCategory ? selectedCategory.category_name : "Items"}
                </h2>
                <span className="muted">
                  {selectedCategory
                    ? `${itemsTotal} item${itemsTotal === 1 ? "" : "s"}`
                    : "Select or create a category to manage items"}
                </span>
              </div>

              {selectedCategory && (
                <input
                  type="search"
                  placeholder="Search items..."
                  value={searchQuery}
                  onChange={(e) => {
                    setSearchQuery(e.target.value);
                    setItemPage(1);
                  }}
                />
              )}
            </div>

            {selectedCategory && canEdit && (
              <form className="row" onSubmit={handleCreateItem}>
                <input
                  placeholder="Item name"
                  value={newItemName}
                  onChange={(e) => setNewItemName(e.target.value)}
                  required
                  maxLength={100}
                  style={{ flex: 2, minWidth: "150px" }}
                />
                <input
                  type="number"
                  min={0}
                  step="any"
                  value={newItemQty}
                  onChange={(e) => setNewItemQty(Number(e.target.value))}
                  required
                  style={{ width: "85px" }}
                />
                <select
                  aria-label="Quantity unit"
                  value={newItemUnit}
                  onChange={(e) => setNewItemUnit(e.target.value as QuantityUnit)}
                >
                  {UNIT_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
                <input
                  placeholder="Comment (optional)"
                  value={newItemComment}
                  onChange={(e) => setNewItemComment(e.target.value)}
                  maxLength={500}
                  style={{ flex: 2, minWidth: "150px" }}
                />
                <button className="btn btn-primary" type="submit">
                  Add Item
                </button>
              </form>
            )}

            {selectedCategory && (
              <>
                {items.length === 0 ? (
                  <p className="muted" style={{ margin: 0 }}>
                    No items found in this category.
                  </p>
                ) : (
                  <table className="table">
                    <thead>
                      <tr>
                        <th>Name</th>
                        <th style={{ width: "130px" }}>Quantity</th>
                        <th>Comment</th>
                        <th style={{ width: "60px" }}>Ver</th>
                        {canEdit && <th style={{ width: "160px" }}>Actions</th>}
                      </tr>
                    </thead>
                    <tbody>
                      {items.map((item) =>
                        editingItemId === item.item_id ? (
                          <tr key={item.item_id}>
                            <td>
                              <input
                                value={editItemName}
                                onChange={(e) => setEditItemName(e.target.value)}
                                style={{ width: "100%" }}
                              />
                              <select
                                value={editItemCategoryId}
                                onChange={(e) => setEditItemCategoryId(Number(e.target.value))}
                                style={{ width: "100%", marginTop: "0.3rem" }}
                              >
                                {categories.map((c) => (
                                  <option key={c.category_id} value={c.category_id}>
                                    {c.category_name}
                                  </option>
                                ))}
                              </select>
                            </td>
                            <td>
                              <div className="row" style={{ flexWrap: "nowrap" }}>
                                <input
                                  type="number"
                                  min={0}
                                  step="any"
                                  value={editItemQty}
                                  onChange={(e) => setEditItemQty(Number(e.target.value))}
                                  style={{ width: "70px" }}
                                />
                                <select
                                  aria-label="Edit quantity unit"
                                  value={editItemUnit}
                                  onChange={(e) => setEditItemUnit(e.target.value as QuantityUnit)}
                                >
                                  {UNIT_OPTIONS.map((opt) => (
                                    <option key={opt.value} value={opt.value}>
                                      {opt.label}
                                    </option>
                                  ))}
                                </select>
                              </div>
                            </td>
                            <td>
                              <input
                                value={editItemComment}
                                onChange={(e) => setEditItemComment(e.target.value)}
                                style={{ width: "100%" }}
                              />
                            </td>
                            <td>v{item.version}</td>
                            <td>
                              <div className="row">
                                <button
                                  type="button"
                                  className="btn btn-primary btn-sm"
                                  onClick={() => handleSaveItem(item.item_id)}
                                >
                                  Save
                                </button>
                                <button
                                  type="button"
                                  className="btn btn-sm"
                                  onClick={() => setEditingItemId(null)}
                                >
                                  Cancel
                                </button>
                              </div>
                            </td>
                          </tr>
                        ) : (
                          <tr key={item.item_id}>
                            <td>{item.name}</td>
                            <td>{formatQuantity(item.quantity, item.unit)}</td>
                            <td className="muted">{item.comment ?? "—"}</td>
                            <td className="muted">v{item.version}</td>
                            {canEdit && (
                              <td>
                                <div className="row">
                                  <button
                                    type="button"
                                    className="btn btn-sm"
                                    onClick={() => startEditItem(item)}
                                  >
                                    Edit
                                  </button>
                                  <button
                                    type="button"
                                    className="btn btn-sm btn-danger"
                                    onClick={() => handleDeleteItem(item.item_id)}
                                  >
                                    Delete
                                  </button>
                                </div>
                              </td>
                            )}
                          </tr>
                        )
                      )}
                    </tbody>
                  </table>
                )}

                {totalPages > 1 && (
                  <div className="row-between">
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={itemPage <= 1}
                      onClick={() => setItemPage((p) => p - 1)}
                    >
                      Previous
                    </button>
                    <span className="muted">
                      Page {itemPage} of {totalPages}
                    </span>
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={itemPage >= totalPages}
                      onClick={() => setItemPage((p) => p + 1)}
                    >
                      Next
                    </button>
                  </div>
                )}
              </>
            )}
          </div>

          {activeTarget?.role === "owner" && (
            <SharePanel
              shares={ownedShares}
              onRefresh={async () => {
                const res = await api.listShares("owner");
                setOwnedShares(res.data);
              }}
            />
          )}
        </section>
      </main>
    </div>
  );
}

export default App;
