import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import java.io.*;

// For each interesting string, finds raw 32-bit pointers to it in memory (tables Ghidra did not link) and prints the neighbourhood.
public class FindStringPointers extends GhidraScript {
  public void run() throws Exception {
    String outFile = getScriptArgs()[0];
    String[] needles = { "wifi_timeout_fail", "conn_timeout_fail", "feedback_timeout_fail", "iap_detect_fail",
        "cpl timeout", "CarPlayserver_restart" };
    Memory mem = currentProgram.getMemory();
    PrintWriter w = new PrintWriter(new FileWriter(outFile, true));
    w.println("##### " + currentProgram.getName());
    for (Data d : ghidra.program.util.DefinedStringIterator.forProgram(currentProgram)) {
      String v = String.valueOf(d.getValue());
      boolean hit = false;
      for (String n : needles) if (v.contains(n)) hit = true;
      if (!hit) continue;
      long abs = d.getAddress().getOffset();
      long base = currentProgram.getImageBase().getOffset();
      w.println("STRING @" + d.getAddress() + " = " + v.trim() + "   (image base " + Long.toHexString(base) + ")");
      int found = 0;
      // absolute pointer, then pointer relative to the image base (unrelocated ELF data)
      for (long a : new long[] { abs, abs - base }) {
      byte[] pat = { (byte) a, (byte) (a >> 8), (byte) (a >> 16), (byte) (a >> 24) };
      Address from = currentProgram.getMinAddress();
      int perPattern = 0;
      while (from != null && perPattern < 8) {
        Address p = mem.findBytes(from, pat, null, true, monitor);
        if (p == null) break;
        found++; perPattern++;
        Function f = getFunctionContaining(p);
        w.println("   pointer(" + (a == abs ? "abs" : "rel") + ") at " + p + (f != null ? "  in function " + f.getName() : "  (data)"));
        for (int k = -2; k <= 3; k++) {
          try {
            Address q = p.add(k * 4);
            long val = mem.getInt(q) & 0xffffffffL;
            Data sd = getDataAt(toAddr(val));
            w.println("      [" + k + "] " + q + " = 0x" + Long.toHexString(val) + (sd != null && sd.getValue() instanceof String ? "  \"" + sd.getValue() + "\"" : ""));
          } catch (Exception e) { }
        }
        from = p.add(1);
      }
      }
      if (found == 0) w.println("   no raw pointer found");
    }
    w.close();
  }
}
