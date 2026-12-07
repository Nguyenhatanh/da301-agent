# Đưa Agent lên Streamlit Community Cloud (miễn phí)

## 0. Chạy thử trên máy (bắt buộc làm trước)
```
cd DA301_Web
pip install -r requirements.txt
streamlit run streamlit_app.py
```
Trình duyệt mở http://localhost:8501. Tải lên dữ liệu, chạy thử bước A đến G.

## 1. Cấu trúc thư mục cần có trong repo (gốc repo)
```
streamlit_app.py
requirements.txt
.streamlit/config.toml
engine/   (pipeline.py, prepare_data.py, ... tất cả file .py)
docs/     (README.md, skills/, cau_hinh.json, ...)
```
Không cần: index.html, agent.html, worker.js, serve.py, CHAY_AGENT.bat (đó là bản web tĩnh, chạy riêng).
Không đưa dữ liệu thật hay TAI_KHOAN_THU.txt lên repo.

## 2. Đưa code lên GitHub
1. Vào https://github.com/new, đặt tên repo (ví dụ `da301-agent`), chọn Public (Community Cloud miễn phí cần repo GitHub; repo Private cũng dùng được khi bạn cấp quyền), bấm Create.
2. Trong thư mục DA301_Web chạy:
```
git init
git add streamlit_app.py requirements.txt .gitignore .streamlit engine docs
git commit -m "Data Analytics Agent"
git branch -M main
git remote add origin https://github.com/<tên-bạn>/da301-agent.git
git push -u origin main
```

## 3. Deploy
1. Vào https://share.streamlit.io và đăng nhập bằng GitHub.
2. Bấm Create app, chọn "Deploy a public app from GitHub".
3. Repository: `<tên-bạn>/da301-agent`; Branch: `main`; Main file path: `streamlit_app.py`.
4. Bấm Advanced settings: chọn Python 3.11 hoặc 3.12.
5. (Tùy chọn) Mục Secrets, dán dòng sau để bật mật khẩu đăng nhập:
```
APP_PASSWORD = "mat-khau-cua-ban"
```
6. Bấm Deploy, chờ 2 đến 5 phút cài thư viện. Xong sẽ có đường dẫn dạng `https://<tên>.streamlit.app`.

## 4. Cập nhật sau này
Sửa file, `git add . && git commit -m "..." && git push`: Streamlit tự cập nhật.

## 5. Lưu ý
- Bản Streamlit xử lý dữ liệu TRÊN SERVER (khác bản web tĩnh xử lý ngay trong trình duyệt). Không tải dữ liệu nhạy cảm lên app công khai; nên bật APP_PASSWORD hoặc để app ở chế độ riêng tư (Share, giới hạn email).
- Gói miễn phí giới hạn khoảng 1 GB RAM; bước F (kiểm thử, replay 2 lần) mất khoảng 1 phút, bình thường.
- Dữ liệu tải lên và kết quả chỉ nằm trong phiên làm việc, không lưu lâu dài: hãy tải đầu ra từng bước và báo cáo về máy.
- App ngủ sau thời gian không dùng; lần mở đầu có thể chậm.
- Nếu lỗi "ModuleNotFoundError": kiểm tra `requirements.txt` ở gốc repo. Nếu lỗi tìm không thấy `engine`: kiểm tra thư mục `engine/` đã được push.
