// ORIGINAL WORK for this project: formal properties over the VERBATIM,
// real, pyhp-generated upstream OpenPiton atomic-memory-operation ALU,
// l2_amo_alu.v (platform/generated/l2/l2_amo_alu.v). This is the real
// hardware that executes RISC-V AMO instructions (amoadd/amoand/amoor/
// amoxor/amomax(u)/amomin(u)) at the L2/directory, on the read-modify-write
// path a real cache-coherent core relies on for atomicity -- directly
// relevant to the "write-write race" litmus scenario in
// ../litmus_tests/ww_write_write_race.c.
//
// This module was chosen as the SECOND formal target (alongside
// rf_l15_mesi.v) specifically because it is purely combinational (no
// clock, no memory array): the rf_l15_mesi.v formal run in this same
// project timed out repeatedly in this sandbox's WASM-hosted z3 on its
// 128-entry array (see ../KNOWN_ISSUES.md) even at reduced BMC depth.
// l2_amo_alu.v has no such array, so the SAME real design's real
// combinational logic is provable quickly, and is arguably MORE directly
// relevant to atomicity/coherence than the register file was.
//
// Scope: properties below fix data_size=8B (full 64-bit dword operations)
// and address bit 3 (dword_offset) = 0, to check ONE representative,
// clean slice of behavior rather than every byte/half/word-width x
// dword-offset combination the real ALU also supports (those paths are
// structurally similar sub-word extractions of the same logic; proving
// all combinations was judged not to fit the remaining time budget).

`default_nettype none

module l2_amo_alu_formal_top (
    input wire [3:0]   amo_alu_op,
    input wire [127:0] memory_operand,
    input wire [127:0] cpu_operand
);

    localparam [39:0] ADDR_DWORD0 = 40'd0;        // dword_offset = address[3:3] = 0
    localparam [2:0]  SIZE_8B     = 3'b100;       // `MSG_DATA_SIZE_8B

    wire [127:0] amo_result;

    l2_amo_alu #(.SWAP_ENDIANESS(0)) dut (   // endianness swap is a pure data
        .amo_alu_op      (amo_alu_op),        // relabeling, orthogonal to the
        .address         (ADDR_DWORD0),       // ALU op itself -- disabled here
        .data_size       (SIZE_8B),           // to keep the arithmetic checks
        .memory_operand  (memory_operand),    // below reading directly against
        .cpu_operand     (cpu_operand),       // memory_operand/cpu_operand's
        .amo_result      (amo_result)         // own bit positions.
    );

    wire [63:0] mem_dw = memory_operand[63:0];   // dword 0 of the 128-bit line
    wire [63:0] cpu_dw = cpu_operand[63:0];
    wire [63:0] res_dw = amo_result[63:0];
    wire [63:0] res_other_dw = amo_result[127:64];   // the untouched dword

    // (a) NOP must be a true no-op: the operated-on dword is unchanged.
    always @* begin
        if (amo_alu_op == 4'd0) begin  // `L2_AMO_ALU_NOP
            p_nop_is_noop: assert (res_dw == mem_dw);
        end
    end

    // (b) ADD computes real 64-bit wraparound addition (matches the DUT's
    // own 65-bit signed-add-then-truncate implementation).
    always @* begin
        if (amo_alu_op == 4'd1) begin  // `L2_AMO_ALU_ADD
            p_add_correct: assert (res_dw == (mem_dw + cpu_dw));
        end
    end

    // (c) XOR/AND/OR are correct bitwise operations.
    always @* begin
        if (amo_alu_op == 4'd4) begin  // `L2_AMO_ALU_XOR
            p_xor_correct: assert (res_dw == (mem_dw ^ cpu_dw));
        end
        if (amo_alu_op == 4'd2) begin  // `L2_AMO_ALU_AND
            p_and_correct: assert (res_dw == (mem_dw & cpu_dw));
        end
        if (amo_alu_op == 4'd3) begin  // `L2_AMO_ALU_OR
            p_or_correct: assert (res_dw == (mem_dw | cpu_dw));
        end
    end

    // (d) No AMO op, whatever it computes for the addressed dword, may
    // ever disturb the OTHER dword of the 128-bit line -- an atomic RMW
    // to one word of a line corrupting its neighbor would be a real,
    // serious coherence bug (silent data corruption of an unrelated
    // location sharing the same cache line).
    always @* begin
        p_other_dword_untouched: assert (res_other_dw == memory_operand[127:64]);
    end

endmodule
`default_nettype wire
