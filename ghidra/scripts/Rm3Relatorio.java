// Relatório do programa aberto: funções, cobertura do .text, origem dos nomes.
// Só leitura. Uso headless:
//   analyzeHeadless <proj> RM3 -process EBOOT.elf -noanalysis -readOnly
//       -scriptPath ghidra/scripts -postScript Rm3Relatorio.java
//@category RM3
import java.util.*;

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.symbol.*;

public class Rm3Relatorio extends GhidraScript {

	@Override
	public void run() throws Exception {
		FunctionManager fm = currentProgram.getFunctionManager();
		MemoryBlock text = currentProgram.getMemory().getBlock(".text");
		AddressSet faixaText = new AddressSet(text.getStart(), text.getEnd());

		int total = 0, semNome = 0, thunks = 0, noText = 0;
		AddressSet coberto = new AddressSet();
		Map<SourceType, Integer> origem = new TreeMap<>();
		List<String> exemplos = new ArrayList<>();
		for (Function f : fm.getFunctions(true)) {
			total++;
			if (f.isThunk()) {
				thunks++;
			}
			if (f.getName().startsWith("FUN_")) {
				semNome++;
			}
			else if (exemplos.size() < 25) {
				exemplos.add(f.getEntryPoint() + " " + f.getName());
			}
			origem.merge(f.getSymbol().getSource(), 1, Integer::sum);
			if (faixaText.contains(f.getEntryPoint())) {
				noText++;
				coberto.add(f.getBody());
			}
		}
		long bytesText = faixaText.getNumAddresses();
		long bytesCobertos = coberto.intersect(faixaText).getNumAddresses();

		// instruções decodificadas no .text, dentro e fora de função
		long instrText = 0;
		InstructionIterator it = currentProgram.getListing().getInstructions(faixaText, true);
		while (it.hasNext()) {
			it.next();
			instrText++;
		}

		println(String.format("funcoes: %d (no .text: %d; thunks: %d; sem nome FUN_: %d)",
			total, noText, thunks, semNome));
		println(String.format(".text: %d B; coberto por corpo de funcao: %d B (%.1f%%)",
			bytesText, bytesCobertos, 100.0 * bytesCobertos / bytesText));
		println(String.format(".text: %d instrucoes decodificadas de %d palavras (%.1f%%)",
			instrText, bytesText / 4, 100.0 * instrText / (bytesText / 4)));
		println("origem dos nomes: " + origem);

		int ext = 0;
		for (Symbol s : currentProgram.getSymbolTable().getExternalSymbols()) {
			ext++;
		}
		println("simbolos externos (importacoes): " + ext);
		println("exemplos de funcoes com nome:");
		for (String e : exemplos) {
			println("  " + e);
		}
	}
}
