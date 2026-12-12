import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import java.io.*;

// Decompiles the function containing each address; if none is defined, scans backwards for a stack-frame prologue,
// disassembles and creates the function first. Args: outFile addr [addr ...]
public class DecompileAt extends GhidraScript {
  private Function ensureFunction(Address a) throws Exception {
    Function f = getFunctionContaining(a);
    if (f != null) return f;
    for (int back = 2; back <= 0x400; back += 2) {
      Address s = a.subtract(back);
      disassemble(s);
      Instruction in = getInstructionAt(s);
      if (in == null) continue;
      String m = in.getMnemonicString();
      String t = in.toString();
      boolean frame = (m.equals("c.addi16sp") || m.equals("c.addi")) && t.contains("sp") && t.contains("-");
      if (frame) { f = createFunction(s, null); if (f != null && f.getBody().contains(a)) return f; }
    }
    return null;
  }
  public void run() throws Exception {
    String[] a = getScriptArgs();
    PrintWriter w = new PrintWriter(new FileWriter(a[0], true));
    DecompInterface di = new DecompInterface();
    di.openProgram(currentProgram);
    for (int i = 1; i < a.length; i++) {
      Function f = ensureFunction(toAddr(a[i]));
      w.println("//===== " + a[i] + (f != null ? "  " + f.getName() + " @ " + f.getEntryPoint() + " size=" + f.getBody().getNumAddresses() : "  NO FUNCTION"));
      if (f == null) continue;
      DecompileResults r = di.decompileFunction(f, 60, monitor);
      w.println(r.decompileCompleted() ? r.getDecompiledFunction().getC() : "// decompile failed");
    }
    w.close();
  }
}
