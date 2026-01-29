import random
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, ClockCycles
from collections import deque

# ==============================================================================
# 1. 辅助函数 & 修正后的模型 (Golden Model)
# ==============================================================================

def mask(width: int) -> int:
    return (1 << width) - 1 if width > 0 else 0

def bits_to_signed(x_bits: int, width: int) -> int:
    x_bits &= mask(width)
    sign = 1 << (width - 1)
    return (x_bits ^ sign) - sign

def signed_to_bits(x: int, width: int) -> int:
    return x & mask(width)

class ItaGeluModel:
    """
    修正后的模型：完美匹配你的 Verilog 逻辑
    1. 输入寄存器 (c, data, sgn) 每个周期都更新 (无视 Enable)。
    2. 计算结果 (poly_sq, gelu_out) 只有在 Enable=1 时才更新。
    """
    def __init__(self, w_in: int, w_const: int, w_out: int):
        self.w_in = w_in
        self.w_const = w_const
        self.w_out = w_out
        self.reset()

    def reset(self):
        self.c_q1 = 0
        self.data_q1 = 0
        self.erf_sgn_q1 = 0
        self.poly_sq_q1 = 0
        self.gelu_out_q2 = 0

    def step(self, data_i_bits: int, b_i_bits: int, c_i_bits: int, calc_en_i: int, calc_en_q_i: int) -> int:
        # 解析输入
        data_i_s = bits_to_signed(data_i_bits, self.w_in)
        b_i_s = bits_to_signed(b_i_bits, self.w_const)
        c_i_s = bits_to_signed(c_i_bits, self.w_const)

        # ---- Stage 1 (Combinational) ----
        # 你的 Verilog: data_sign_ext = {{...}, data_i}
        data_sign_ext_bits = signed_to_bits(data_i_s, self.w_const)
        data_sign_ext_s = bits_to_signed(data_sign_ext_bits, self.w_const)
        
        erf_sgn_d = 1 if data_i_s < 0 else 0
        
        # erf_abs = erf_sgn ? -data : data
        if erf_sgn_d:
            erf_abs_bits = signed_to_bits(-data_sign_ext_s, self.w_const)
        else:
            erf_abs_bits = signed_to_bits(data_sign_ext_s, self.w_const)
        erf_abs_s = bits_to_signed(erf_abs_bits, self.w_const)

        neg_b_bits = signed_to_bits(-b_i_s, self.w_const)
        neg_b_s = bits_to_signed(neg_b_bits, self.w_const)
        
        # Clipping
        erf_clipped_s = neg_b_s if erf_abs_s > neg_b_s else erf_abs_s
        
        # Poly Calc
        poly_s = bits_to_signed(signed_to_bits(erf_clipped_s + b_i_s, self.w_const), self.w_const)
        
        # MUX Logic for Poly Square
        # Verilog: poly_sq_d = (calc_en_i) ? poly_d*poly_d : poly_sq_q1;
        if calc_en_i:
            prod = poly_s * poly_s
            poly_sq_d = signed_to_bits(prod, self.w_out)
        else:
            poly_sq_d = self.poly_sq_q1

        # ---- Stage 2 (Combinational uses Q1) ----
        poly_sq_q1_s = bits_to_signed(self.poly_sq_q1, self.w_out)
        c_q1_s = bits_to_signed(self.c_q1, self.w_const)
        data_q1_s = bits_to_signed(self.data_q1, self.w_in)
        
        erf_L_s = bits_to_signed(signed_to_bits(poly_sq_q1_s + c_q1_s, self.w_out), self.w_out)
        
        if self.erf_sgn_q1:
            gelu_erf_s = bits_to_signed(signed_to_bits(-erf_L_s, self.w_out), self.w_out)
        else:
            gelu_erf_s = erf_L_s
            
        gelu_sum_s = bits_to_signed(signed_to_bits(gelu_erf_s + c_q1_s, self.w_out), self.w_out)
        
        # MUX Logic for Output
        # Verilog: gelu_out_q1 = (calc_en_q_i) ? data_q1 * gelu_sum_q1 : gelu_out_q2;
        if calc_en_q_i:
            gelu_prod = data_q1_s * gelu_sum_s
            gelu_out_q1 = signed_to_bits(gelu_prod, self.w_out)
        else:
            gelu_out_q1 = self.gelu_out_q2

        # ---- Sequential Update (寄存器更新) ----
        # ⚠️ 关键修正：这里是无条件更新，匹配你的 Verilog else 块
        self.c_q1 = signed_to_bits(c_i_s, self.w_const)
        self.data_q1 = signed_to_bits(data_i_s, self.w_in)
        self.erf_sgn_q1 = erf_sgn_d
        
        # MUX 后的结果写入寄存器
        self.poly_sq_q1 = poly_sq_d
        self.gelu_out_q2 = gelu_out_q1

        return self.gelu_out_q2

def drive_signed(dut_sig, x: int):
    w = len(dut_sig)
    dut_sig.value = signed_to_bits(x, w)

# ==============================================================================
# 2. 自动探测测试 (Auto-Discovery Testbench)
# ==============================================================================

@cocotb.test()
async def test_ita_gelu_random(dut):
    """
    Phase 1: 自动探测流水线延时
    Phase 2: 使用 FIFO 队列进行随机验证
    """
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())

    # --- 初始化 ---
    w_in = len(dut.data_i)
    w_out = len(dut.data_o)
    w_const = max(len(dut.b_i), len(dut.c_i))
    model = ItaGeluModel(w_in, w_const, w_out)
    
    dut.calc_en_i.value = 0
    dut.calc_en_q_i.value = 0
    drive_signed(dut.data_i, 0)
    drive_signed(dut.b_i, -5)
    drive_signed(dut.c_i, 7)
    
    # 复位多等一会
    dut.rst_ni.value = 0
    await ClockCycles(dut.clk_i, 5)
    dut.rst_ni.value = 1
    await RisingEdge(dut.clk_i)

    # ==========================
    # Phase 1: 探测延时 (Discovery)
    # ==========================
    dut._log.info("🚀 Phase 1: 正在自动探测流水线延时...")
    
    # 构造一个能产生非零输出的激励
    # x=10, b=-5, c=7 -> data_q1=10, sum 非0 -> out 非0
    probe_x = 10
    
    # 计算模型预期值 (预热模型直到稳定)
    model.reset()
    # 第一次 step: 数据进 Q1
    model.step(probe_x, -5, 7, 1, 1) 
    # 第二次 step: 数据从 Q1 到 Output
    expected_val = model.step(0, -5, 7, 1, 1) 
    
    if expected_val == 0:
        raise ValueError("⚠️ 测试用例无效：模型预测输出为0，无法探测延时。请检查 b/c 参数。")

    # 发送硬件激励 (Pulse)
    drive_signed(dut.data_i, probe_x)
    dut.calc_en_i.value = 1
    dut.calc_en_q_i.value = 1
    await RisingEdge(dut.clk_i)
    
    # 撤销激励 (变回0)
    drive_signed(dut.data_i, 0)
    
    # 逐周期监听
    detected_latency = -1
    for i in range(1, 10):
        await RisingEdge(dut.clk_i) # 等待结果出来
        got = int(dut.data_o.value)
        if got == expected_val:
            detected_latency = i
            dut._log.info(f"✅ 检测到流水线延时: {detected_latency} 周期")
            break
            
    if detected_latency == -1:
        raise RuntimeError("❌ 探测失败：10个周期内未收到预期输出。硬件可能一直输出0。")

    # ==========================
    # Phase 2: 随机验证 (Random with FIFO)
    # ==========================
    dut._log.info(f"🎲 Phase 2: 开始随机测试 (延时={detected_latency})...")
    
    # 重新复位
    dut.rst_ni.value = 0
    await ClockCycles(dut.clk_i, 3)
    dut.rst_ni.value = 1
    await RisingEdge(dut.clk_i)
    
    model.reset()
    expected_queue = deque() # FIFO 队列
    random.seed(2026)
    
    N_TESTS = 1000
    for cycle in range(N_TESTS):
        # 1. 生成随机数
        x_val = random.randint(-(1 << (w_in - 1)), (1 << (w_in - 1)) - 1)
        b_val = -5
        c_val = 7
        en1 = 1 if random.random() < 0.8 else 0
        en2 = 1 if random.random() < 0.8 else 0

        # 2. 驱动硬件
        drive_signed(dut.data_i, x_val)
        drive_signed(dut.b_i, b_val)
        drive_signed(dut.c_i, c_val)
        dut.calc_en_i.value = en1
        dut.calc_en_q_i.value = en2

        # 3. 驱动模型 & 入队
        model_out = model.step(x_val, b_val, c_val, en1, en2)
        expected_queue.append(model_out)

        # 4. 步进
        await RisingEdge(dut.clk_i)

        # 5. 检查 (利用延时队列)
        # 硬件比模型慢 N 个周期，所以我们从队列里取 N 周期前存入的数据
        # 模型的输出其实是 "Next State"，所以它相当于 Cycle 1 的结果。
        # 如果 Detected Latency = 2 (Cycle 0 input -> Cycle 2 output)
        # 我们需要缓冲 size = latency - 1
        
        buffer_wait_cycles = detected_latency - 1
        
        if len(expected_queue) > buffer_wait_cycles:
            exp = expected_queue.popleft()
            got = int(dut.data_o.value)
            
            if got != exp:
                got_s = bits_to_signed(got, w_out)
                exp_s = bits_to_signed(exp, w_out)
                raise AssertionError(
                    f"\n❌ Mismatch @Loop {cycle}:"
                    f"\n   Got: {got_s} (0x{got:x})"
                    f"\n   Exp: {exp_s} (0x{exp:x})"
                    f"\n   (Queue Depth: {len(expected_queue)})"
                )
                
    dut._log.info("🎉 恭喜！所有测试通过！")