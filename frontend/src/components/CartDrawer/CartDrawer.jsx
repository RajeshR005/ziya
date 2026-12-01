import { useState, useEffect, useCallback } from 'react';
import { HiXMark, HiPlus, HiMinus, HiOutlineShoppingCart } from 'react-icons/hi2';
import { getCart, updateCart } from '../../services/api';
import { useAuth } from '../../hooks/useAuth';
import styles from './CartDrawer.module.css';

export default function CartDrawer({ onClose, onCartCountChange, onUnauthorized }) {
  const { token } = useAuth();
  const [cartData, setCartData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [updatingId, setUpdatingId] = useState(null);
  const [error, setError] = useState('');

  const fetchCart = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await getCart(token);
      if (data.status === 0) {
        setCartData({ products: [], un_available_products: [], total_cart_value: 0, total_items: 0 });
        onCartCountChange?.(0);
      } else {
        setCartData(data);
        const totalItems =
          typeof data.total_items === 'number'
            ? data.total_items
            : (data.products || []).reduce((sum, item) => sum + (item.quantity || 1), 0);
        onCartCountChange?.(totalItems);
      }
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized?.();
        return;
      }
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [token, onCartCountChange, onUnauthorized]);

  useEffect(() => {
    fetchCart();
  }, [fetchCart]);

  const handleUpdateQty = async (cartItemId, newQty) => {
    if (updatingId !== null) return;
    setUpdatingId(cartItemId);
    setError('');
    try {
      await updateCart(cartItemId, newQty, token);
      await fetchCart();
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized?.();
        return;
      }
      setError(err.message);
    } finally {
      setUpdatingId(null);
    }
  };

  const handleRemove = async (cartItemId) => {
    if (updatingId !== null) return;
    setUpdatingId(cartItemId);
    setError('');
    try {
      await updateCart(cartItemId, 0, token);
      await fetchCart();
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized?.();
        return;
      }
      setError(err.message);
    } finally {
      setUpdatingId(null);
    }
  };

  const products = cartData?.products || [];
  const unavailableProducts = cartData?.un_available_products || [];
  const total = cartData?.total_cart_value || 0;

  return (
    <>
      <div className={styles.overlay} onClick={onClose} />
      <div className={styles.drawer} id="cart-drawer">
        <div className={styles.header}>
          <h2 className={styles.title}>Your Cart</h2>
          <button className={styles.closeBtn} onClick={onClose} aria-label="Close cart">
            <HiXMark />
          </button>
        </div>

        <div className={styles.body}>
          {loading && <div className={styles.loading}>Loading cart...</div>}

          {error && <div className={styles.error}>{error}</div>}

          {!loading && !error && products.length === 0 && unavailableProducts.length === 0 && (
            <div className={styles.empty}>
              <HiOutlineShoppingCart className={styles.emptyIcon} />
              <p className={styles.emptyText}>Your cart is empty</p>
            </div>
          )}

          {!loading &&
            products.map((item) => {
              const qty = item.quantity ?? 1;
              const isBusy = updatingId === item.cart_item_id;
              const atMaxStock =
                typeof item.stock_quantity === 'number' && qty >= item.stock_quantity;

              return (
                <div key={item.cart_item_id} className={styles.cartItem}>
                  <div className={styles.itemInfo}>
                    <div className={styles.itemName}>{item.product_name}</div>
                    <div className={styles.itemBrand}>{item.brand}</div>
                    <div className={styles.itemPrice}>
                      ₹{item.price?.toLocaleString('en-IN')}
                      {qty > 1 && ` × ${qty} = ₹${(item.line_total ?? item.price * qty).toLocaleString('en-IN')}`}
                    </div>
                  </div>
                  <div className={styles.itemActions}>
                    <div className={styles.qtyControls}>
                      <button
                        className={styles.qtyBtn}
                        onClick={() => handleUpdateQty(item.cart_item_id, qty - 1)}
                        disabled={isBusy}
                        aria-label="Decrease quantity"
                      >
                        <HiMinus size={12} />
                      </button>
                      <span className={styles.qtyValue}>{qty}</span>
                      <button
                        className={styles.qtyBtn}
                        onClick={() => handleUpdateQty(item.cart_item_id, qty + 1)}
                        disabled={isBusy || atMaxStock}
                        aria-label="Increase quantity"
                      >
                        <HiPlus size={12} />
                      </button>
                    </div>
                    <button
                      className={styles.removeBtn}
                      onClick={() => handleRemove(item.cart_item_id)}
                      disabled={isBusy}
                    >
                      Remove
                    </button>
                  </div>
                </div>
              );
            })}

          {!loading && unavailableProducts.length > 0 && (
            <div className={styles.error} style={{ marginTop: '12px' }}>
              {unavailableProducts.length} item(s) in your cart are currently unavailable.
            </div>
          )}
        </div>

        {products.length > 0 && (
          <div className={styles.footer}>
            <div className={styles.totalRow}>
              <span className={styles.totalLabel}>Total</span>
              <span className={styles.totalValue}>₹{total.toLocaleString('en-IN')}</span>
            </div>
          </div>
        )}
      </div>
    </>
  );
}
