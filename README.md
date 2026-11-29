# Đồ án đồng bộ hóa tín hiệu 5G NR

Repository mô phỏng và kiểm thử bài toán đồng bộ hóa tín hiệu 5G NR. Mã nguồn
được tổ chức theo kiến trúc `src`, có môi trường Python riêng, test tự động và
cấu hình cho các thí nghiệm quét tham số.

## Trạng thái các cổng

- [x] **G1. Môi trường mô phỏng.** Python 3.12.3, bộ phụ thuộc đã khóa và các
  lệnh Make đã hợp nhất vào `main`. [PR #2](https://github.com/mk60022101/doan1/pull/2)
- [x] **G2/C1. Sinh chuỗi và ánh xạ PCI.** Đã đối chiếu cả 3 chuỗi PSS và 1.008
  chuỗi SSS (336 chuỗi cho mỗi `N_ID^2`) với TS 38.211 V17.8.0. Kiểm thử xác
  nhận 6 fingerprint cố định, các tính chất tương quan và toàn bộ 1.008 PCI.
- [ ] **G3. OFDM và AWGN.** Bước tiếp theo là triển khai ánh xạ PSS/SSS và
  cyclic prefix trên `feat/03-ofdm`, sau đó đo SNR với kênh AWGN.
- [ ] **G4. Kênh UAV.** Kiểm tra trễ đa đường, Doppler và CFO.
- [ ] **G5. Bộ thu A0 và A1.** Khôi phục timing và PCI, rồi kiểm tra bù CFO thô.
- [ ] **G6/C3. Bộ thu A2 và đồng bộ noiseless.** Xác minh PSS, SSS, PCI và
  timing đều đúng trong ít nhất 100 lần thử trên waveform. Đo chi phí xử lý
  và đóng góp của từng bước bù CFO.
- [ ] **G7. Mô phỏng Monte Carlo.** Hoàn thiện các chỉ số, chạy sweep và tái
  tạo hình từ kết quả.
- [ ] **G8. Báo cáo, slide và demo.** Kiểm tra khả năng tái lập độc lập và
  hoàn thiện tài liệu nghiệm thu.

Các nhánh và tiêu chí nghiệm thu được ghi trong [kế hoạch triển khai](docs/PLAN.md#feature-branches-and-acceptance).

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

Bộ test đối chiếu từng chuỗi với một bộ sinh tham chiếu độc lập trong 100 lần
lặp, kiểm tra 6 fingerprint SHA-256, tính chất tương quan, ID ngoài miền và
ánh xạ đủ 1.008 PCI.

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
PSS:           3/3 unique sequences............... PASS
SSS:           1008/1008 cases.................... PASS
PCI:           1008/1008 values................... PASS
Reference:     6 fixed vectors.................... PASS
Determinism:   100 repetitions.................... PASS
------------------------------------------------------------
RESULT: 100% NOISELESS VALIDATION PASSED
```

Hình PNG ghi kết quả kiểm tra sinh chuỗi của G2. C3 cần các lần thử riêng
trên waveform để đo khả năng khôi phục timing và PCI của bộ thu.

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

Công thức PSS và SSS theo mục 7.4.2.2.1 và 7.4.2.3.1 của
[3GPP TS 38.211 V17.8.0](https://www.etsi.org/deliver/etsi_ts/138200_138299/138211/17.08.00_60/ts_138211v170800p.pdf).
