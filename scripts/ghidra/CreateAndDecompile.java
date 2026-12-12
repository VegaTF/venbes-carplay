import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import java.io.*;

// Creates a function at each given entry address (if missing) and decompiles it. Args: outFile entry [entry ...]
public class CreateAndDecompile extends GhidraScript {
  public void run() throws Exception {
    String[] a = getScriptArgs();
    PrintWriter w = new PrintWriter(new FileWriter(a[0], true));
    DecompInterface di = new DecompInterface();
    di.openProgram(currentProgram);
    for (int i = 1; i < a.length; i++) {
      Address e = toAddr(a[i]);
      Function f = getFunctionAt(e);
      if (f == null) { disassemble(e); f = createFunction(e, null); }
      w.println("//===== " + a[i] + (f != null ? "  " + f.getName() + " size=" + f.getBody().getNumAddresses() : "  CREATE FAILED"));
      if (f == null) continue;
      DecompileResults r = di.decompileFunction(f, 120, monitor);
      w.println(r.decompileCompleted() ? r.getDecompiledFunction().getC() : "// decompile failed");
    }
    w.close();
  }
}
