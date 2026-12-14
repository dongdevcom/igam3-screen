# iGam3 trong Proxmox LXC

Bản standalone chạy ngay tại thư mục giải nén. Có thể chạy bằng tài khoản thuộc nhóm `dialout` có quyền ghi vào thư mục ứng dụng. Ví dụ dưới đây dùng root trong container Debian 13, cổng `/dev/ttyACM0` và thư mục mới `/opt/igam3-lxc`. Không chạy trên host Proxmox.

## Cài trong container

Kiểm tra cổng đã được chuyển vào LXC. Dừng bản cũ đang giữ màn hình trước khi chạy bản mới. Giữ nguyên thư mục cũ để quay lại khi cần. Bộ cài cần Internet và Python 3.13 trên Debian 13.

```bash
ls -l /dev/ttyACM0
apt-get update
apt-get install -y python3-venv ca-certificates
mkdir /opt/igam3-lxc && tar -xzf /root/igam3-lxc.tar.gz -C /opt/igam3-lxc
cd /opt/igam3-lxc
bash install.sh --standalone --port /dev/ttyACM0
./igam3-screen doctor
./igam3-screen kuma https://example.org/status/all --test
./igam3-screen kuma https://example.org/status/all
```

Thay URL ví dụ bằng trang công khai của bạn. Lệnh cuối kiểm tra kết nối trước khi lưu và bật màn hình. Cờ `--test` chỉ kiểm tra. Khi cài từ mã nguồn, bỏ bước giải nén và chạy bộ cài từ thư mục dự án riêng. Cài lại sẽ tạo lại theme và cấu hình cổng. Sao lưu thư mục trước khi nâng cấp.

## Hiển thị

- `./igam3-screen kuma URL --layout auto --interval 30 --seconds 8` chuyển giữa tổng quan và danh sách. Có thể chọn `overview`, `list` hoặc `grid`. Danh sách ưu tiên DOWN. % là uptime 24 giờ. Chấm màu lần lượt chỉ UP xanh lá, DOWN đỏ, chờ vàng, bảo trì xanh dương và chưa biết xám.
- Thêm `--rotate` để xen kẽ Kuma và bảng thông số mỗi 60 giây. Khi chuyển chế độ, ứng dụng mở lại cổng nên màn hình có thể tối trong giây lát. Bảng thông số dùng dữ liệu mà container nhìn thấy.
- `./igam3-screen mode stats` chuyển về bảng thông số. `./igam3-screen mode kuma` dùng lại URL đã lưu. `./igam3-screen orientation portrait` chọn chiều dọc.
- Khi API lỗi, màn hình giữ mẫu gần nhất trong bộ nhớ và hiện RETRY, sau hai chu kỳ hiện STALE. Tuổi dữ liệu tính từ lần tải thành công. Khi khởi động lại mà chưa có dữ liệu, ứng dụng hiện thông báo chờ hoặc lỗi.
- Mở Web Panel cục bộ bằng `./igam3-screen panel --no-open`. Qua SSH trực tiếp vào container, chuyển tiếp cổng 8686 về localhost. Chỉ mở LAN trên mạng tin cậy bằng `./igam3-screen web --password` rồi `./igam3-screen web --lan on`. Web Panel dùng HTTP. Tắt LAN bằng `./igam3-screen web --lan off`.

## Vận hành

Dùng `./igam3-screen run` ở foreground hoặc `./igam3-screen start` để chạy nền. Các lệnh `stop`, `restart`, `status`, `logs` và `doctor` dùng cùng tiền tố. Trạng thái active cho biết tiến trình quản lý đang chạy, kể cả khi chờ thiết bị. Nếu LXC mất ánh xạ sau khi tháo USB, cần khôi phục đường dẫn bên trong container. Chương trình thử lại sau 5 giây. Thư mục `.standalone` chứa khóa, ảnh xem trước và nhật ký, đồng thời đánh dấu kiểu cài đặt. Không cần D-Bus, udevd hay systemd user session.

## Tự bật màn hình khi container khởi động (tùy chọn)

Nếu PID 1 là systemd, dùng unit cấp hệ thống sau khi đã kiểm tra màn hình. Unit này dành cho đường dẫn trên và chạy bằng root. Nó chỉ gọi start/stop khi container bật hoặc tắt. CLI và Web Panel vẫn quản lý tiến trình. Không bật Web Panel LAN tự động. Trạng thái autostart trong CLI chỉ phản ánh tính năng nội bộ, kiểm tra unit bằng `systemctl is-enabled igam3-lxc`.

```bash
install -m 0644 systemd/igam3-lxc.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now igam3-lxc
```

## Quay lại bản trước

Nếu đã dùng unit tùy chọn, chạy `systemctl disable --now igam3-lxc` trước. Chạy `bash uninstall.sh` trong thư mục standalone để dừng màn và Web Panel LAN, lưu nhật ký và khôi phục app/config.yaml ban đầu. Thư mục mã nguồn, môi trường Python và cấu hình người dùng vẫn còn. Khởi động lại bản trước từ thư mục cũ nếu có.
