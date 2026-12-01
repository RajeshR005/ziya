const API_BASE = (
  import.meta.env.VITE_API_BASE_URL || 'https://ziya-backend.onrender.com/ziya'
).replace(/\/+$/, '');

const DEFAULT_TIMEOUT_MS = 15000;
const CHAT_TIMEOUT_MS = 35000;

/**
 * Generic fetch wrapper with timeout and structured error handling.
 */
async function request(endpoint, options = {}, timeoutMs = DEFAULT_TIMEOUT_MS) {
  const url = `${API_BASE}${endpoint}`;
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(url, {
      ...options,
      signal: controller.signal,
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      const err = new Error(
        errorData.detail || errorData.msg || `Request failed (${response.status})`,
      );
      err.status = response.status;
      throw err;
    }

    return await response.json();
  } catch (error) {
    if (error.name === 'AbortError') {
      throw new Error('Request timed out. Please try again.');
    }
    if (error.message === 'Failed to fetch') {
      throw new Error('Unable to connect to server. Please ensure the backend is running.');
    }
    throw error;
  } finally {
    clearTimeout(timeoutId);
  }
}

function authHeaders(token) {
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/* ─── Auth ─────────────────────────────────────────────── */

export async function loginUser(email, password) {
  const formData = new URLSearchParams();
  formData.append('username', email);
  formData.append('password', password);

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), DEFAULT_TIMEOUT_MS);

  try {
    const response = await fetch(`${API_BASE}/login`, {
      method: 'POST',
      signal: controller.signal,
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: formData,
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok || data.status === 0 || !data.access_token) {
      throw new Error(data.detail || data.msg || 'Invalid credentials');
    }

    return data;
  } catch (error) {
    if (error.name === 'AbortError') {
      throw new Error('Login request timed out. Please try again.');
    }
    if (error.message === 'Failed to fetch') {
      throw new Error('Unable to connect to server. Please ensure the backend is running.');
    }
    throw error;
  } finally {
    clearTimeout(timeoutId);
  }
}

export async function registerUser(userData) {
  const data = await request('/user_registration', {
    method: 'POST',
    body: JSON.stringify(userData),
  });

  if (data.status === 0) {
    throw new Error(data.msg || 'Registration failed');
  }

  return data;
}

/* ─── Chat ─────────────────────────────────────────────── */

export async function sendChatMessage(message, threadId, accessToken = null) {
  return request(
    '/chat',
    {
      method: 'POST',
      headers: authHeaders(accessToken),
      body: JSON.stringify({
        message,
        thread_id: threadId,
        access_token: accessToken,
      }),
    },
    CHAT_TIMEOUT_MS,
  );
}

/* ─── Products ─────────────────────────────────────────── */

export async function getAllProducts() {
  return request('/get_all_products');
}

export async function getOneProduct(productId) {
  return request(`/get_one_product/${productId}`);
}

export async function filterProducts(params) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, val]) => {
    if (val != null && val !== '') query.append(key, val);
  });
  return request(`/filter_products/?${query.toString()}`);
}

export async function getCategories() {
  return request('/categories');
}

export async function getBrands() {
  return request('/brands');
}

export async function getTopRated() {
  return request('/top_rated');
}

export async function getReviews(productIds) {
  return request('/get_reviews', {
    method: 'POST',
    body: JSON.stringify(productIds),
  });
}

/* ─── Cart (Auth Required) ─────────────────────────────── */

export async function getCart(token) {
  return request('/get_cart', {
    headers: authHeaders(token),
  });
}

export async function addToCart(productId, quantity, token) {
  const query = new URLSearchParams({ product_id: productId, quantity: quantity || 1 });
  return request(`/cart?${query.toString()}`, {
    method: 'POST',
    headers: authHeaders(token),
  });
}

export async function updateCart(cartItemId, quantity, token) {
  const query = new URLSearchParams({ cart_item_id: cartItemId, quantity });
  return request(`/cart_update?${query.toString()}`, {
    method: 'POST',
    headers: authHeaders(token),
  });
}
