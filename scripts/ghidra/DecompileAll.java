import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import java.io.*;

// Decompiles every defined function into one text file. Args: outFile
public class DecompileAll extends GhidraScript {
  public void run() throws Exception {
    String[] a = getScriptArgs();
    PrintWriter w = new PrintWriter(new BufferedWriter(new FileWriter(a[0])));
    DecompInterface di = new DecompInterface();
    di.openProgram(currentProgram);
    int n = 0;
    for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
      if (monitor.isCancelled()) break;
      DecompileResults r = di.decompileFunction(f, 20, monitor);
      w.println("//===== " + f.getEntryPoint() + " size=" + f.getBody().getNumAddresses());
      w.println(r.decompileCompleted() ? r.getDecompiledFunction().getC() : "// decompile failed");
      n++;
    }
    w.println("// functions: " + n);
    w.close();
  }
}
