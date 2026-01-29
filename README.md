# ITA Accelerator Verification Framework



## 📖 English Description

### Overview
This project is a **Python-first, agile verification framework** designed for the **Integer Transformer Accelerator (ITA)**. Utilizing **Cocotb** and **Verilator**, it provides a robust environment for verifying complex non-linear arithmetic units (like GELU, Softmax) and matrix operations (Attention).

Unlike traditional constrained-random testbenches, this framework features **Auto-Latency Discovery** and **Cycle-Accurate Modeling**, solving common synchronization issues in pipelined hardware verification.

### ✨ Key Features

* **🧪 Cycle-Accurate Golden Model**
    * Implemented a bit-true Python reference model that perfectly mimics RTL behavior.
    * Accurately models **unconditional register updates** and **clock-gating logic**, resolving mismatch bugs caused by enable-signal toggling.
    
* **🕵️ Auto-Latency Discovery**
    * Features a "Probe & Handshake" mechanism that automatically detects the pipeline depth of the DUT (Design Under Test) at runtime.
    * Automatically configures Scoreboard FIFO depth, making the testbench **latency-agnostic** (reusable for GELU, Softmax, etc., regardless of their pipeline stages).

* **🎲 Robust Regression Testing**
    * **Constrained Random**: Weighted random generation for inputs, enable signals, and reset interruptions.
    * **Accuracy Sweep**: Specific scripts to verify fixed-point precision against IEEE 754 floating-point standards.
    * **Corner Cases**: Automatic coverage of boundary values (Zero, Max/Min Int, Overflow thresholds).

### 🚀 Quick Start

#### Prerequisites
* Python 3.10+
* Verilator 5.0+
* Cocotb (`pip install cocotb cocotb-test`)

#### Running the Test
To run the regression test for the GELU unit with waveform logging:

```bash
cd cocotb/gelu
make run-logged SIM=verilator
```

The results (PASS/FAIL) and detected latency will be printed in the terminal. Waveforms are saved to `logs/report.vcd`.



### 📂 Project Structure

```
ITA-Verification/
├── rtl/              # SystemVerilog source code (ITA cores)
├── cocotb/           # Verification environment
│   ├── gelu/         # Testbench for GELU unit
│   │   ├── test_ita_gelu.py  # Main test: Random + Auto-Latency
│   │   ├── Makefile          # Cocotb makefile
│   │   └── ...
│   ├── common/       # Reusable drivers/monitors
│   └── ...
└── README.md         # This file
```



## 📖 中文介绍

### 项目概述

本项目是一个针对 **整数 Transformer 加速器 (ITA)** 的敏捷验证框架。基于 **Cocotb** 和 **Verilator** 构建，旨在解决传统硬件验证中流水线时序对齐难、模型开发复杂的痛点。

该平台不仅支持 GELU、Softmax 等核心算子的功能验证，还实现了**自动化流水线探测**与**周期精确建模**，能够高效定位复杂的时序逻辑 Bug。

### ✨ 核心亮点

- **🧪 周期精确 (Cycle-Accurate) 黄金模型**
  - 使用 Python 构建了 Bit-true 级别的参考模型。
  - 精确模拟了硬件的**无条件寄存器更新**与**门控输出逻辑**，成功复现并修复了 RTL 在随机 Enable 切换下的数据错位问题，确保软硬件状态 100% 一致。
- **🕵️ 自动延时探测 (Auto-Latency Discovery)**
  - 设计了动态握手协议，Testbench 在仿真初始化阶段自动发送探测包并计算硬件流水线深度。
  - 根据探测结果自动配置 Scoreboard 的缓冲队列，实现了**“延时无关”**的通用验证，同一套脚本可直接适配不同流水线深度的算子。
- **🎲 全流程自动化回归**
  - **受限随机测试**：覆盖稀疏/密集传输、复位打断、背靠背传输等场景。
  - **精度扫描**：针对定点数算子，自动对比硬件输出与 IEEE 754 浮点理论值的误差分布。
  - **自动调试辅助**：Mismatch 发生时自动抓取模型内部状态与波形时间戳，提升调试效率。

### 🚀 快速开始

#### 环境依赖

- Python 3.10+
- Verilator 5.0+
- Cocotb 

#### 运行仿真

进入相应的算子目录（以 GELU 为例）并执行 Make 命令：

```bash
cd cocotb/gelu
make run-logged SIM=verilator
```

终端将实时显示自动探测到的流水线级数（Latency）及测试通过情况。波形文件将生成于 `logs/report.vcd`。

------

### 📜 License

This project relies on the ITA hardware source code, licensed under the **Solderpad Hardware License v0.51**. Verification scripts are provided under the same terms to facilitate open-source hardware research.
