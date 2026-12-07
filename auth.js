// Đăng nhập DEMO phía trình duyệt: một người dùng BA, KHÔNG bảo vệ dữ liệu.
const USER = { id: "ba", name: "Business Analyst", hash: "a3381a5ec32ed68ba20adf4c943a770c5e0f5a7acf1521cc83f2157878eb7c7d" };
const sha = async (t) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(t)))].map((b) => b.toString(16).padStart(2, "0")).join("");
const Auth = {
  current() { try { return sessionStorage.getItem("sdx_user") === USER.id ? USER : null; } catch { return null; } },
  async login(id, pw) { if (id !== USER.id || (await sha(pw)) !== USER.hash) throw new Error("Sai tên đăng nhập hoặc mật khẩu"); sessionStorage.setItem("sdx_user", USER.id); },
  demo() { sessionStorage.setItem("sdx_user", USER.id); },
  logout() { sessionStorage.removeItem("sdx_user"); location.replace("login.html"); },
};
