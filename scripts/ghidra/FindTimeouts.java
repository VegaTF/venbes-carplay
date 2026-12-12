import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.*;
import java.util.*;

public class FindTimeouts extends GhidraScript {
  public void run() throws Exception {
    String outDir = getScriptArgs()[0];
    new File(outDir).mkdirs();
    String[] needles = { "wifi_timeout_fail", "conn_timeout_fail", "feedback_timeout_fail", "iap_detect_fail",
        "cpl timeout", "g_cpl_conn_suc", "lib_carplay_start", "lib_carplay_wifi_info", "CarPlayserver_restart",
        "rfcomm", "CMD_BT_CONNECT_STATA", "CMD_BT_DELETE_STATA" };
    DecompInterface di = new DecompInterface();
    di.openProgram(currentProgram);
    Map<String, Set<Function>> byNeedle = new LinkedHashMap<>();
    for (Data d : ghidra.program.util.DefinedStringIterator.forProgram(currentProgram)) {
      String v = String.valueOf(d.getValue());
      for (String n : needles) {
        if (!v.contains(n)) continue;
        for (Reference r : getReferencesTo(d.getAddress())) {
          Function f = getFunctionContaining(r.getFromAddress());
          if (f != null) byNeedle.computeIfAbsent(n + "  [" + v.trim() + "]", k -> new LinkedHashSet<>()).add(f);
        }
      }
    }
    Set<Function> all = new LinkedHashSet<>();
    PrintWriter idx = new PrintWriter(new FileWriter(outDir + File.separator + currentProgram.getName() + ".index.txt"));
    for (Map.Entry<String, Set<Function>> e : byNeedle.entrySet()) {
      idx.println(e.getKey());
      for (Function f : e.getValue()) { idx.println("    " + f.getName() + " @ " + f.getEntryPoint()); all.add(f); }
    }
    idx.close();
    for (Function f : all) {
      DecompileResults res = di.decompileFunction(f, 60, monitor);
      if (!res.decompileCompleted()) continue;
      PrintWriter w = new PrintWriter(new FileWriter(outDir + File.separator + currentProgram.getName() + "." + f.getName() + "_" + f.getEntryPoint().toString().replace(":", "_") + ".c"));
      w.println(res.getDecompiledFunction().getC());
      w.close();
    }
    println("FindTimeouts: " + all.size() + " functions written for " + currentProgram.getName());
  }
}
