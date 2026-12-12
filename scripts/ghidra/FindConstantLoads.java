import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.scalar.Scalar;

// Prints lui/c.lui + addi/addiw/c.addiw/c.addi sequences that build one of the given constants inside a function.
// Args: functionEntry value[,value...]
public class FindConstantLoads extends GhidraScript {
  static Scalar scalar(Instruction i, int k) {
    for (Object o : i.getOpObjects(k)) if (o instanceof Scalar) return (Scalar) o;
    return null;
  }
  public void run() throws Exception {
    String[] a = getScriptArgs();
    Function f = getFunctionAt(toAddr(a[0]));
    if (f == null) { println("CL no function at " + a[0]); return; }
    java.util.Set<Long> want = new java.util.HashSet<>();
    for (String s : a[1].split(",")) want.add(Long.parseLong(s));
    InstructionIterator it = currentProgram.getListing().getInstructions(f.getBody(), true);
    while (it.hasNext()) {
      Instruction i = it.next();
      String m = i.getMnemonicString();
      if (m.equals("lui") || m.equals("c.lui")) {
        Scalar hi = scalar(i, 1);
        if (hi == null) continue;
        long h = (hi.getValue() & 0xfffffL) << 12;
        Instruction n = i.getNext();
        for (int k = 0; k < 3 && n != null; k++, n = n.getNext()) {
          Scalar lo = scalar(n, n.getMnemonicString().startsWith("c.") ? 1 : 2);
          if (lo == null || !n.getMnemonicString().contains("addi")) continue;
          long v = h + lo.getSignedValue();
          if (want.contains(v))
            println("CL " + v + "  " + i.getAddress() + " " + i + "  ;  " + n.getAddress() + " " + n + "  bytes " + bytes(i) + " | " + bytes(n));
        }
      } else if (m.equals("addi") || m.equals("c.li") || m.equals("addiw")) {
        for (int k = 0; k < i.getNumOperands(); k++) {
          Scalar s = scalar(i, k);
          if (s != null && want.contains(s.getSignedValue()) && s.getSignedValue() > 1000)
            println("CL " + s.getSignedValue() + "  " + i.getAddress() + " " + i + "  bytes " + bytes(i));
        }
      }
    }
  }
  static String bytes(Instruction i) throws Exception {
    StringBuilder sb = new StringBuilder();
    for (byte b : i.getBytes()) sb.append(String.format("%02x", b));
    return sb.toString();
  }
}
