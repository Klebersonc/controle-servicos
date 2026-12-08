import json
import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import main


class TestServiceGuard(unittest.TestCase):
    def test_escapar_ps(self) -> None:
        self.assertEqual(main.escapar_ps("AnyDesk"), "AnyDesk")
        self.assertEqual(main.escapar_ps("Srv'Teste"), "Srv''Teste")

    def test_obter_executavel_e_script_usa_base_prefix(self) -> None:
        exe, script = main.obter_executavel_e_script()
        self.assertTrue(os.path.exists(exe))
        self.assertTrue(script.endswith("main.py"))
        self.assertNotIn(".venv", exe.lower())

    @patch("main.subprocess.run")
    def test_consultar_status_unico(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(stdout="STATE : 4 RUNNING\n")
        self.assertEqual(main.consultar_status_unico("Spooler"), "Running")

        mock_run.return_value = MagicMock(stdout="STATE : 1 STOPPED\n")
        self.assertEqual(main.consultar_status_unico("Spooler"), "Stopped")

    @patch("main.subprocess.run")
    def test_verificar_app_no_boot(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=0)
        self.assertTrue(main.verificar_app_no_boot())

        mock_run.return_value = MagicMock(returncode=1)
        self.assertFalse(main.verificar_app_no_boot())

    @patch("main.subprocess.run")
    def test_listar_dependentes_ativos_ignora_idioma(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(
            stdout=(
                "[SC] EnumDependentServices: entriesread = 2\n\n"
                "NOME_DO_SERVIÇO: SessionEnv\nNOME_PARA_EXIBIÇÃO: Config\n"
                "    ESTADO : 4  RUNNING\n\n"
                "NOME_DO_SERVIÇO: Parado\nNOME_PARA_EXIBIÇÃO: X\n"
                "    ESTADO : 1  STOPPED\n"
            )
        )
        self.assertEqual(main.listar_dependentes_ativos("X"), ["SessionEnv"])

    def test_carregar_selecionados_formato_antigo_e_novo(self) -> None:
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = os.path.join(pasta, "sel.json")
            app = MagicMock()
            with patch("main.ARQUIVO_SELECIONADOS", arquivo):
                with open(arquivo, "w", encoding="utf-8") as f:
                    json.dump(["AnyDesk"], f)
                main.ServiceGuardApp.carregar_servicos_selecionados(app)
                self.assertEqual(app.servicos_selecionados, {"anydesk"})
                self.assertEqual(app.start_type_original, {})

                with open(arquivo, "w", encoding="utf-8") as f:
                    json.dump({"AnyDesk": "Manual", "Outro": None}, f)
                main.ServiceGuardApp.carregar_servicos_selecionados(app)
                self.assertEqual(app.servicos_selecionados, {"anydesk", "outro"})
                self.assertEqual(app.start_type_original, {"anydesk": "Manual"})

                app.todos_servicos = [
                    {"name": "AnyDesk", "display": "", "status": "", "start_type": ""}
                ]
                main.ServiceGuardApp.salvar_servicos_selecionados(app)
                with open(arquivo, encoding="utf-8") as f:
                    self.assertEqual(
                        json.load(f), {"AnyDesk": "Manual", "outro": None}
                    )

    def test_mutex_bloqueia_segunda_instancia(self) -> None:
        with patch("main.NOME_MUTEX", "Local\\ServiceGuardTeste"):
            self.assertFalse(main.existe_outra_instancia())
            self.assertTrue(main.existe_outra_instancia())

    def test_finalizar_lote_reporta_falhas(self) -> None:
        app = MagicMock()
        main.ServiceGuardApp.finalizar_lote_e_atualizar(
            app, 3, "Start", True, ["Spooler"]
        )
        kwargs = app.atualizar_interface.call_args.kwargs
        self.assertIn("2 de 3", kwargs["msg_personalizada"])
        self.assertIn("Spooler", kwargs["msg_personalizada"])
        self.assertTrue(kwargs["msg_erro"])

        main.ServiceGuardApp.finalizar_lote_e_atualizar(app, 3, "Start", True, [])
        self.assertFalse(app.atualizar_interface.call_args.kwargs["msg_erro"])


if __name__ == "__main__":
    unittest.main()
