# Đồ án đồng bộ hóa tín hiệu 5G NR

Repository mô phỏng và kiểm thử bài toán đồng bộ hóa tín hiệu 5G NR. Mã nguồn
được tổ chức theo kiến trúc `src`, có môi trường Python riêng, test tự động và
cấu hình cho các thí nghiệm quét tham số.

## Tiến độ theo sprint

**Hiện tại ở Sprint 2.** Đã hợp nhất phần triển khai của **5/8 cổng (G1–G5)**
vào `main` trên GitHub. Phần đo Pd/RMSE sơ bộ của G5 còn mở. [PR #6](https://github.com/mk60022101/doan1/pull/6)

**G6/C3 đã đạt kiểm tra cục bộ** trên `feat/08-a2` và đang chờ hợp nhất.
Sau khi G6 hợp nhất, bước tiếp theo là `feat/09-metrics` cho Sprint 3.

### Sprint 1 · Nền tảng mô phỏng (3/3, hoàn thành)

- [x] **G1. Môi trường mô phỏng.** Python 3.12.3, bộ phụ thuộc đã khóa và các
  lệnh Make đã hợp nhất vào `main`. [PR #2](https://github.com/mk60022101/doan1/pull/2)
- [x] **G2/C1. Sinh chuỗi và ánh xạ PCI.** Đã đối chiếu cả 3 chuỗi PSS và 1.008
  chuỗi SSS (336 chuỗi cho mỗi `N_ID^2`) với TS 38.211 V17.8.0. Kiểm thử xác
  nhận 6 fingerprint cố định, các tính chất tương quan và toàn bộ 1.008 PCI.
  Đối chiếu độc lập lần nữa khớp cả 1.008 vector SSS tham chiếu và 3
  fingerprint SSS.
- [x] **G3/C2. OFDM và AWGN.** Đã hợp nhất vào `main`. [PR #4](https://github.com/mk60022101/doan1/pull/4)
  - [x] Vòng lặp OFDM tại SCS 15, 30 và 60 kHz có sai số tương đối tối đa
    `2.84e-16`, dưới ngưỡng `1e-10`.
  - [x] Đã đo đường cong phát hiện A0 trong AWGN tại SCS 30 kHz và CFO 0 Hz
    với 1.000 lần thử mỗi điểm SNR. Sai lệch SNR đo được tối đa 0,005 dB.
  - [x] Checkout sạch vượt qua 29 kiểm thử, lint và các demo G2/G3.

### Sprint 2 · Kênh UAV và đồng bộ (2/3 phần triển khai đã hợp nhất)

- [x] **G4/C4. Kênh UAV.** Đã hợp nhất vào `main`. [PR #5](https://github.com/mk60022101/doan1/pull/5)
  - [x] TDL-A 100 ns cho trễ tối đa 7, 15 và 30 mẫu tại SCS 15, 30 và 60 kHz.
  - [x] Đã kiểm tra dấu Doppler và CFO. Sai số Doppler tương đối tối đa đo từ
    pha trong thử nghiệm một đường truyền là `7.073e-13`, dưới ngưỡng 1%.
  - [x] 46 kiểm thử, lint và các demo G2–G4 đều đạt.
- [x] **G5. Bộ thu A0 và A1.** Đã hợp nhất bù CFO thô cho A1 vào `main`. [PR #6](https://github.com/mk60022101/doan1/pull/6)
  - [x] 62 kiểm thử và lint đều đạt. Demo A1 (`make demo STAGE=a1`) khôi
    phục đúng timing và PCI trong 5/5 ca không nhiễu tại SCS mặc định 15 kHz.
    Các lần chạy với SCS 30 và 60 kHz cũng đạt 5/5 ca.
  - [ ] Đo sơ bộ xác suất phát hiện (Pd) và RMSE cho A0 và A1.
- [ ] **G6/C3. Bộ thu A2 và đồng bộ noiseless.** Đã kiểm tra cục bộ, chờ hợp nhất.
  - [x] A0, A1 và A2 mỗi bộ thu khôi phục đúng PSS, SSS, PCI và timing trong
    108/108 lần thử không nhiễu, gồm 36 lần tại mỗi SCS 15, 30 và 60 kHz.
  - [x] A2 đạt 21/21 ca CFO không nhiễu và giảm sai số trong cả 12 ca lệch lưới.

### Sprint 3 · Đánh giá Monte Carlo (0/1, chưa bắt đầu)

- [ ] **G7. Mô phỏng Monte Carlo.** Hoàn thiện các chỉ số, chạy sweep và tái
  tạo hình từ kết quả.

### Sprint 4 · Báo cáo và nghiệm thu (0/1, chưa bắt đầu)

- [ ] **G8. Báo cáo, slide và demo.** Kiểm tra khả năng tái lập độc lập và
  hoàn thiện tài liệu nghiệm thu.

Các nhánh và tiêu chí nghiệm thu được ghi trong [kế hoạch triển khai](docs/PLAN.md#feature-branches-and-acceptance).

## Cấu trúc thư mục

```text
CODE/
├── src/
│   └── nr_sync/
│       ├── sequences.py       # PSS, SSS và ánh xạ PCI - đã triển khai
│       ├── ofdm.py            # Ánh xạ PSS/SSS, IFFT/FFT và CP
│       ├── channel.py         # AWGN, đa đường, Doppler và CFO
│       ├── synchronizer.py    # Bộ thu A0 và A1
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

## Demo waveform và AWGN G3

```bash
make demo STAGE=ofdm
make demo STAGE=awgn
```

`STAGE=ofdm` ghi sai số vòng lặp và kết quả A0 noiseless theo từng SCS vào
`results/g3/g3_ofdm.json`. SSB mô phỏng có bốn ký hiệu OFDM, 240 sóng mang
con, FFT trực chuẩn 512 điểm và CP cố định 36 mẫu mỗi ký hiệu. Sai số tương
đối lớn nhất trong lần chạy mặc định là khoảng `2.84e-16` với ngưỡng C2
`1e-10`.

`STAGE=awgn` ghi `g3_awgn.png`, `g3_awgn.csv` và `g3_awgn.json` trong
`results/g3/`. Cấu hình mặc định dùng SCS 30 kHz và CFO 0 Hz, hiệu chỉnh
trên 20.000 mẫu thu chỉ chứa nhiễu và 20.000 mẫu thu chỉ chứa PSS và nhiễu,
rồi chạy 1.000 lần thử tại mỗi điểm từ -15 đến 20 dB, bước 5 dB.
SNR dùng công suất trung bình trên các mẫu hữu ích
của PSS và SSS. Ngưỡng phát hiện, seed và khoảng tin cậy Wilson 95% được
ghi trong JSON. Kết quả mặc định tại -15 dB là 831/1.000 PSS đúng và
690/1.000 SSS và PCI đúng. Từ -10 đến 20 dB, mỗi chỉ số đạt 1.000/1.000.

## Demo kênh UAV G4

```bash
make demo STAGE=channel
```

Demo ghi `results/g4/g4_channel.json` với seed, công suất tap, trễ theo mẫu,
Doppler và tổng CFO cấu hình và đo được. Profile TDL-A dùng độ trải trễ RMS
100 ns. Sau khi làm tròn và gộp công suất của các tap trùng mẫu, trễ tối đa
là 7, 15 và 30 mẫu tại SCS 15, 30 và 60 kHz. Mỗi tap phức được giữ cố
định trong một burst. Doppler và CFO dao động cộng thành một độ lệch tần
số chung. Demo đo độ dốc pha của tín hiệu đơn đường tại góc 0° và 180°
để kiểm tra dấu và sai số tương đối dưới 1%. [Profile TDL-A](configs/tdl_a.yaml)

## Demo bù CFO thô G5

```bash
make demo STAGE=a1
```

Ở SCS 15 kHz, A1 dùng bước lưới CFO 7,5 kHz. `A0Config.max_abs_cfo_hz`
mặc định là 18 kHz, cho lưới đến ±22,5 kHz. Demo dùng lưới đến ±150 kHz
cho ca 28 GHz. A0 và A1 xử lý cùng một tín hiệu noiseless tại CFO bằng 0,
khoảng ±17,99 kHz (3,5 GHz) và ±143,89 kHz (28 GHz).
`results/g5/g5_a1.json` ghi seed, CFO đưa vào và ước lượng, timing và PCI
của từng bộ thu. Demo yêu cầu A1 khôi phục đúng timing và PCI với sai số CFO
không quá nửa bước lưới.

## Demo bù CFO tinh G6

```bash
make demo STAGE=a2
```

Demo ghi số lần khôi phục chính xác của từng bộ thu và sai số CFO theo Hz
cho từng ca vào `results/g6/g6_a2.json`. Trong các ca lệch lưới không nhiễu,
sai số tuyệt đối của A1 lần lượt là 1.875, 3.750 và 7.500 Hz tại SCS 15, 30
và 60 kHz. Sai số đo được của A2 là 0 Hz trong các ca này.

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
