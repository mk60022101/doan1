# Đồ án đồng bộ hóa tín hiệu 5G NR

Repository mô phỏng và kiểm thử bài toán đồng bộ hóa tín hiệu 5G NR. Mã nguồn
được tổ chức theo kiến trúc `src`, có môi trường Python riêng, test tự động và
cấu hình cho các thí nghiệm quét tham số.

## Trạng thái các cổng

### G1 - Thiết lập môi trường và kiến trúc mã nguồn

Đã hoàn thành:

- Khởi tạo Git repository trên Linux/Ubuntu.
- Tổ chức mã lõi trong `src/nr_sync`.
- Tổ chức kiểm thử trong `tests`.
- Tổ chức thí nghiệm và cấu hình chạy hàng loạt trong `experiments`.
- Tạo môi trường ảo `.venv`.
- Ghim NumPy, SciPy, Matplotlib, pytest và PyYAML trong `requirements.txt`.
- Khóa các phiên bản phụ thuộc và công cụ build trong `requirements.lock`.
- Cấu hình đóng gói editable bằng `pyproject.toml`.

### G2 - Sinh và kiểm thử tín hiệu đồng bộ

Đã hoàn thành module `src/nr_sync/sequences.py`:

- Sinh đủ 3 chuỗi PSS theo `N_ID^2` trong miền `{0, 1, 2}`.
- Sinh đủ 336 chuỗi SSS theo `N_ID^1` trong miền `[0, 335]` kết hợp với
	3 giá trị `N_ID^2`.
- Ánh xạ chính xác `PCI = 3 * N_ID^1 + N_ID^2`, phủ toàn bộ 1008 PCI từ 0
	đến 1007.
- Chuỗi đầu ra có 127 phần tử BPSK trong `{-1, +1}` và xác định hoàn toàn
	theo input.

Cổng C1/C3 được kiểm thử trong môi trường lý tưởng, không nhiễu và không CFO.
Bộ test kiểm tra toàn bộ miền PSS, SSS và PCI trong tối thiểu 100 lần lặp.

Điểm quan trọng: chỉ nhìn thấy `3 passed` chưa đủ để kết luận công thức đúng.
Vì vậy test hiện tại còn có oracle độc lập viết lại recurrence/interleaving
theo TS 38.211, 6 fingerprint SHA-256 cố định của các vector tham chiếu và
kiểm tra các input ngoài miền. Nhờ đó, nếu sửa sai công thức nhưng vẫn trả về
vector dài 127 gồm `+1/-1`, test sẽ thất bại.

## Mục tiêu demo hiện tại có ý nghĩa gì?

Mục tiêu “chạy pytest trực tiếp và đạt 100% trong kịch bản Noiseless” là một
cổng kiểm tra nền tảng, chưa phải toàn bộ hệ thống đồng bộ hóa. Nó chứng minh
rằng phần sinh vector ban đầu đã đúng và ổn định:

1. Mỗi `N_ID^2` tạo ra đúng một PSS dài 127.
2. Mỗi cặp `N_ID^1, N_ID^2` tạo ra đúng một SSS dài 127.
3. Công thức PCI phủ đủ 1008 giá trị.
4. Cùng input luôn cho cùng output trong 100 lần lặp.

Nó chưa chứng minh bộ thu đã tìm được timing từ waveform thực tế. Để đạt mục
tiêu cuối của đồ án, cần phát triển tiếp theo thứ tự: OFDM và CP, kênh AWGN/
đa đường/Doppler/CFO, bộ phát hiện A0-A2, sau đó mới đo Pd/Pfa/RMSE và chạy
sweep. Mỗi bước cần thêm test trước khi chuyển sang bước kế tiếp.

## Cấu trúc thư mục

```text
CODE/
├── src/
│   └── nr_sync/
│       ├── sequences.py       # PSS, SSS và ánh xạ PCI - đã triển khai
│       ├── ofdm.py            # Tài nguyên, IFFT/FFT và CP - khung G3
│       ├── channel.py         # AWGN, đa đường, Doppler, CFO - khung G3
│       ├── synchronizer.py    # A0, A1, A2 - khung G4
│       └── metrics.py         # Pd, Pfa, RMSE, CI - khung G5
├── tests/
│   └── test_module_structure.py
├── experiments/
│   ├── run_sweep.py
│   └── sweep_config.yaml
├── notebooks/
│   └── 01_exploration.ipynb
├── Makefile
├── requirements.lock
├── requirements.txt
├── pyproject.toml
└── README.md
```

## Yêu cầu môi trường

- Môi trường tham chiếu Linux/Ubuntu x86-64
- GNU Make và CPython 3.12.3 có hỗ trợ `venv`
- Internet trong lần cài dependency đầu tiên

## Cài đặt

Từ thư mục `CODE`:

```bash
make help
make setup
```

`make setup` dùng lệnh `python3.12` mặc định. Nếu CPython 3.12.3 nằm ở
đường dẫn khác, chạy `make setup PYTHON_BOOTSTRAP=/duong/dan/python3.12`.
Lệnh tạo hoặc dùng lại `.venv` tương thích, cài các phiên bản đã khóa và
cài package ở chế độ editable. Nếu đã có `.venv` dùng phiên bản Python
khác hoặc dùng package hệ thống, hãy chuyển thư mục đó ra ngoài repository
trước khi chạy lại `make setup`.

## Chạy kiểm thử và kiểm tra mã nguồn

Chạy toàn bộ test và kiểm tra thụt lề, khoảng trắng trong Git diff:

```bash
make test
make lint
```

Test chính của G2 là:

```bash
make test TESTS=tests/test_module_structure.py
```

Kết quả đã xác nhận: `3 passed`, bao gồm kiểm tra exhaustive 100 vòng và
kiểm tra đủ 1008 giá trị PCI.

Sau khi bổ sung kiểm tra tham chiếu, kết quả đầy đủ hiện tại là `5 passed`:
oracle công thức, fingerprint vector, input validation, exhaustive Noiseless
và PCI coverage.

## Demo trực quan G2

Pytest là bằng chứng tự động, nhưng output của nó chỉ là trạng thái pass/fail.
Để có kết quả nhìn thấy được trong báo cáo, chạy:

```bash
make demo
```

Lệnh này sẽ:

- kiểm tra lại toàn bộ PSS, SSS và PCI trong môi trường noiseless;
- đối chiếu 6 fingerprint vector cố định để bắt lỗi công thức;
- in báo cáo theo từng tiêu chí thay vì chỉ hiện dấu chấm pytest;
- tạo `results/g2/g2_noiseless_report.png` với 4 biểu đồ: PSS, SSS, ánh xạ PCI
	và trạng thái kiểm thử;
- tạo `results/g2/g2_noiseless_report.json` để lưu số liệu có thể trích vào báo cáo.

Kết quả mẫu:

```text
G2 NOISELESS DEMO
============================================================
PSS:           3/3 unique sequences ........ PASS
SSS:           1008/1008 cases ........ PASS
PCI:           1008/1008 values ................. PASS
Determinism:   100 repetitions ............... PASS
------------------------------------------------------------
RESULT: 100% NOISELESS VALIDATION PASSED
```

Hình PNG sinh ra là artifact để đưa vào slide. Nó chứng minh G2 đã vượt qua
giai đoạn sinh vector, nhưng chưa phải kết quả Pd của bộ đồng bộ trên waveform.

## Chạy notebook

Cài thêm Jupyter khi cần chạy notebook. Từ thư mục `CODE`:

```bash
.venv/bin/python -m pip install --no-build-isolation -c requirements.lock -e '.[notebook]'
.venv/bin/jupyter lab
```

Sau đó mở `notebooks/01_exploration.ipynb`. Notebook hiện dùng để kiểm tra
khả năng import các module và sẽ được mở rộng khi hoàn thành các cổng OFDM,
kênh truyền và bộ đồng bộ.

## Thí nghiệm quét tham số

Cấu hình mẫu nằm ở `experiments/sweep_config.yaml`. Bộ chạy hàng loạt nằm ở
`experiments/run_sweep.py` và đã có giao diện cho seed, thư mục kết quả và
resume; phần mô phỏng chi tiết sẽ được nối vào các module ở các cổng tiếp theo.

## Tài liệu tham chiếu

Các công thức PSS, SSS và PCI được triển khai theo 3GPP TS 38.211, mục
7.4.2 về tín hiệu đồng bộ SS/PBCH block.
