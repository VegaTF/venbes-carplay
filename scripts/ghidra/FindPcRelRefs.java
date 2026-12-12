import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.lang.Register;
import ghidra.program.model.listing.*;
import ghidra.program.model.scalar.Scalar;
import java.io.*;
import java.util.*;

// Finds code that builds a string address with auipc/lui + addi (references Ghidra did not link) and decompiles the functions using
// strings that match the keywords. Args: outDir [keyword,keyword,...]
public class FindPcRelRefs extends GhidraScript {
  static final String[] DEFAULT_KEYS = { "timeout", "fail", "retry", "wifi", "iap_", "conn" };


  static Scalar scalar(Instruction i, int k) {
    for (Object o : i.getOpObjects(k)) if (o instanceof Scalar) return (Scalar) o;
    return null;
  }

  static Register reg(Instruction i, int k) {
    for (Object o : i.getOpObjects(k)) if (o instanceof Register) return (Register) o;
    return null;
  }

  public void run() throws Exception {
    String outDir = getScriptArgs()[0];
    String[] keys = getScriptArgs().length > 1 ? getScriptArgs()[1].split(",") : DEFAULT_KEYS;
    new File(outDir).mkdirs();

    // address -> string, for strings matching a keyword (plus the already-known logger string as a sanity check)
    Map<Long, String> targets = new HashMap<>();
    for (Data d : ghidra.program.util.DefinedStringIterator.forProgram(currentProgram)) {
      String v = String.valueOf(d.getValue());
      boolean hit = v.contains("g_cpl_conn_suc");
      for (String k : keys) if (v.toLowerCase().contains(k.toLowerCase())) hit = true;
      if (hit) targets.put(d.getAddress().getOffset(), v.trim());
    }
    println("targets: " + targets.size());

    Map<Function, Set<String>> found = new LinkedHashMap<>();
    InstructionIterator it = currentProgram.getListing().getInstructions(true);
    while (it.hasNext() && !monitor.isCancelled()) {
      Instruction first = it.next();
      String m = first.getMnemonicString();
      boolean pcRel = m.equals("auipc");
      if (!pcRel && !m.equals("lui") && !m.equals("c.lui")) continue;
      Register rd = reg(first, 0);
      Scalar sc = scalar(first, 1);
      if (rd == null || sc == null) continue;
      long hi = ((sc.getValue() & 0xfffffL) << 12) & 0xffffffffL;
      if (pcRel) hi = (hi + first.getAddress().getOffset()) & 0xffffffffL;
      Instruction nx = first.getNext();
      for (int i = 0; i < 10 && nx != null; i++, nx = nx.getNext()) {
        String nm = nx.getMnemonicString();
        long lo;
        if (nm.equals("addi") && rd.equals(reg(nx, 1)) && scalar(nx, 2) != null) lo = scalar(nx, 2).getSignedValue();
        else if (nm.equals("c.addi") && rd.equals(reg(nx, 0)) && scalar(nx, 1) != null) lo = scalar(nx, 1).getSignedValue();
        else continue;
        long t = (hi + lo) & 0xffffffffL;
        String s = targets.get(t);
        if (s == null) continue;
        Function f = getFunctionContaining(first.getAddress());
        if (f != null) found.computeIfAbsent(f, k -> new LinkedHashSet<>()).add("@" + Long.toHexString(t) + " " + s);
      }
    }

    PrintWriter idx = new PrintWriter(new FileWriter(outDir + File.separator + currentProgram.getName() + ".luiaddi.txt"));
    DecompInterface di = new DecompInterface();
    di.openProgram(currentProgram);
    int n = 0;
    for (Map.Entry<Function, Set<String>> e : found.entrySet()) {
      Function f = e.getKey();
      idx.println(f.getName() + " @ " + f.getEntryPoint() + "  size=" + f.getBody().getNumAddresses());
      for (String s : e.getValue()) idx.println("    " + s);
      if (n++ < 60) {
        DecompileResults res = di.decompileFunction(f, 60, monitor);
        if (res.decompileCompleted()) {
          String fn = currentProgram.getName() + "." + f.getName() + "_" + f.getEntryPoint().toString().replace(":", "_") + ".c";
          PrintWriter w = new PrintWriter(new FileWriter(outDir + File.separator + fn));
          w.println(res.getDecompiledFunction().getC());
          w.close();
        }
      }
    }
    idx.close();
    println("FindPcRelRefs: " + found.size() + " functions reference matching strings in " + currentProgram.getName());
  }
}
