import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import java.io.*;

// Decompiles the functions at the given addresses. Args: outFile addr [addr ...]
public class DecompileAt extends GhidraScript {
  public void run() throws Exception {
    String[] a = getScriptArgs();
    PrintWriter w = new PrintWriter(new FileWriter(a[0], true));
    DecompInterface di = new DecompInterface();
    di.openProgram(currentProgram);
    for (int i = 1; i < a.length; i++) {
      Function f = getFunctionContaining(toAddr(a[i]));
      w.println("//===== " + a[i] + (f != null ? "  " + f.getName() + " @ " + f.getEntryPoint() + " size=" + f.getBody().getNumAddresses() : "  NO FUNCTION"));
      if (f == null) continue;
      DecompileResults r = di.decompileFunction(f, 60, monitor);
      w.println(r.decompileCompleted() ? r.getDecompiledFunction().getC() : "// decompile failed");
    }
    w.close();
  }
}
