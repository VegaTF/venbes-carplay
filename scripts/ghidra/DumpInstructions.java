import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;

// Prints instructions with mnemonic and operands. Args: startAddress [count]
public class DumpInstructions extends GhidraScript {
  public void run() throws Exception {
    String[] a = getScriptArgs();
    int count = a.length > 1 ? Integer.parseInt(a[1]) : 30;
    Instruction ins = getInstructionAt(toAddr(a[0]));
    if (ins == null) { println("no instruction at " + a[0]); return; }
    for (int i = 0; i < count && ins != null; i++, ins = ins.getNext()) {
      StringBuilder sb = new StringBuilder();
      for (int k = 0; k < ins.getNumOperands(); k++) {
        sb.append(" op").append(k).append("=").append(ins.getDefaultOperandRepresentation(k));
        sb.append("{reg=").append(ins.getRegister(k)).append(",sc=").append(ins.getScalar(k)).append("}");
      }
      println("DI " + ins.getAddress() + " " + ins.getMnemonicString() + sb);
    }
  }
}
