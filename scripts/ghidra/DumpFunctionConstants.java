import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;

// Prints every instruction of a function that has a literal operand >= 1000 (any mnemonic), plus lui sequences. Args: functionEntry
public class DumpFunctionConstants extends GhidraScript {
  public void run() throws Exception {
    Function f = getFunctionAt(toAddr(getScriptArgs()[0]));
    if (f == null) { println("DC no function"); return; }
    InstructionIterator it = currentProgram.getListing().getInstructions(f.getBody(), true);
    int n = 0;
    while (it.hasNext()) {
      Instruction i = it.next();
      String m = i.getMnemonicString();
      if (m.contains("lui") || m.contains("addiw") || m.equals("li") || m.equals("c.li")) println("DC " + i.getAddress() + " " + i);
      n++;
    }
    println("DC total instructions " + n + " size " + f.getBody().getNumAddresses());
  }
}
