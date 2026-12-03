import os
import unittest
from unittest.mock import patch

from app import app
from features.feliponetica import (
    convert_to_feliponetica,
    convert_to_feliponetica_pollito,
)


class FeliponeticaWordApiTests(unittest.TestCase):
    def setUp(self):
        self.previous_api_key = app.config.get("FELIPONETICA_WORD_API_KEY")
        self.previous_testing = app.config.get("TESTING", False)
        app.config.update(TESTING=True, FELIPONETICA_WORD_API_KEY="test-word-key")
        self.client = app.test_client()

    def tearDown(self):
        app.config["TESTING"] = self.previous_testing
        if self.previous_api_key is None:
            app.config.pop("FELIPONETICA_WORD_API_KEY", None)
        else:
            app.config["FELIPONETICA_WORD_API_KEY"] = self.previous_api_key

    def test_word_api_requires_a_valid_bearer_token(self):
        missing_key = self.client.post(
            "/api/feliponetica/word",
            json={"text": "hello"},
        )
        invalid_key = self.client.post(
            "/api/feliponetica/word",
            headers={"Authorization": "Bearer wrong-key"},
            json={"text": "hello"},
        )

        self.assertEqual(missing_key.status_code, 401)
        self.assertEqual(missing_key.get_json()["error"], "A valid bearer token is required.")
        self.assertEqual(invalid_key.status_code, 401)
        self.assertEqual(invalid_key.headers["WWW-Authenticate"], "Bearer")

    def test_page_transcription_returns_json_when_login_is_required(self):
        response = self.client.post(
            "/api/feliponetica/transcribe-page",
            json={"text": "hello"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.content_type, "application/json")
        self.assertEqual(
            response.get_json()["error"],
            "Your session has expired. Please sign in again.",
        )

    def test_page_transcription_still_works_for_authenticated_user(self):
        with self.client.session_transaction() as browser_session:
            browser_session["username"] = "student"
            browser_session["role"] = "student"

        response = self.client.post(
            "/api/feliponetica/transcribe-page",
            json={"text": "you", "dialect": "pollito"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["result"], "yu")

    def test_word_api_returns_source_and_feliponetica_with_punctuation(self):
        text = "And, hello!\nCats-dogs."
        response = self.client.post(
            "/api/feliponetica/word",
            headers={"Authorization": "Bearer test-word-key"},
            json={"text": text},
        )

        payload = response.get_json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["text"], text)
        self.assertEqual(payload["dialect"], "pollito")
        self.assertTrue(payload["result"].startswith("End, "))
        self.assertIn("!\n", payload["result"])
        self.assertIn("-", payload["result"])
        self.assertTrue(payload["result"].endswith("."))
        self.assertEqual(
            payload["formatted_text"],
            f"{text}\r\n{payload['result']}",
        )

    def test_word_api_applies_pollito_rules_without_changing_gallo(self):
        headers = {"Authorization": "Bearer test-word-key"}
        pollito = self.client.post(
            "/api/feliponetica/word",
            headers=headers,
            json={"text": "you near fill", "dialect": "pollito"},
        )
        gallo = self.client.post(
            "/api/feliponetica/word",
            headers=headers,
            json={"text": "you near fill", "dialect": "gallo"},
        )

        self.assertEqual(pollito.status_code, 200)
        self.assertEqual(pollito.get_json()["result"], "yu ni-r fiol")
        self.assertEqual(gallo.status_code, 200)
        self.assertEqual(gallo.get_json()["result"], "iu niʰr fiʰl")

    def test_word_api_validates_payload(self):
        response = self.client.post(
            "/api/feliponetica/word",
            headers={"Authorization": "Bearer test-word-key"},
            json={"text": "hello", "dialect": "unsupported"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.get_json()["error"],
            "dialect must be pollito or gallo",
        )

    def test_and_is_end_for_both_dialects_and_punctuation_is_preserved(self):
        self.assertEqual(convert_to_feliponetica("and"), "end")
        self.assertEqual(convert_to_feliponetica_pollito("And,"), "End,")
        self.assertEqual(convert_to_feliponetica("AND!"), "END!")
        self.assertEqual(
            convert_to_feliponetica_pollito("hello,\nworld!").count("\n"),
            1,
        )
        self.assertEqual(
            convert_to_feliponetica_pollito("don't stop, well-known!"),
            "dount stap, weol-noun!",
        )

    def test_pollito_yuw_uses_yu_without_changing_gallo(self):
        self.assertEqual(
            convert_to_feliponetica_pollito("you use yule"),
            "yu yus yuol",
        )
        self.assertEqual(
            convert_to_feliponetica("you use yule"),
            "iu ius iuol",
        )

    def test_pollito_adds_requested_vowel_r_boundaries_only(self):
        words = "near fear clear steer here hair bear stare stair fair chair"
        self.assertEqual(
            convert_to_feliponetica_pollito(words),
            "ni-r fi-r kli-r sti-r jii-r je-r be-r ste-r ste-r fe-r che-r",
        )
        self.assertEqual(
            convert_to_feliponetica(words),
            "niʰr fiʰr kliʰr stiʰr jir jer ber ster ster fer cher",
        )

    def test_pollito_dark_l_spellings_without_changing_gallo(self):
        words = "fill full feel pool milk help little cold yellow"
        self.assertEqual(
            convert_to_feliponetica_pollito(words),
            "fiol fuol fiiol puuol miolk jeolp li-tol kould ye-lou",
        )
        self.assertEqual(
            convert_to_feliponetica(words),
            "fiʰl ful fiol puuol miʰlk jelp liʰ-tuʰl kould lle-lou",
        )

    def test_pollito_uses_ted_and_ded_for_regular_ed_endings(self):
        words = "excited wanted needed hated ended folded"
        self.assertEqual(
            convert_to_feliponetica_pollito(words),
            "ek-sai-ted wan-ted nii-ded jei-ted en-ded foul-ded",
        )
        self.assertEqual(
            convert_to_feliponetica(words),
            "iʰk-sai-tuʰd wa˂n-tuʰd ni-duʰd jei-tuʰd en-duʰd foul-duʰd",
        )

    def test_pollito_transcribes_contractions_and_standalone_an(self):
        self.assertEqual(
            convert_to_feliponetica_pollito(
                "Don't I'm shouldn't wouldn't couldn't"
            ),
            "dount aim shu-dent wu-dent ku-dent",
        )
        self.assertEqual(
            convert_to_feliponetica_pollito("I’m shouldn’t"),
            "aim shu-dent",
        )
        self.assertEqual(
            convert_to_feliponetica_pollito("an An AN and And AND"),
            "en En EN end End END",
        )
        self.assertEqual(convert_to_feliponetica("an"), "aʰn")
        self.assertEqual(convert_to_feliponetica("don't"), "dount")

    def test_gallo_transcribes_apostrophe_contractions_as_whole_words(self):
        self.assertEqual(
            convert_to_feliponetica("Don't I'm shouldn't wouldn't couldn't"),
            "dount aim shu-dent wu-dent ku-dent",
        )
        self.assertEqual(convert_to_feliponetica("I’m"), "aim")

    def test_gallo_maps_final_unstressed_ah0_to_e(self):
        self.assertEqual(
            convert_to_feliponetica(
                "students eaten sudden woman thousand moment shouldn't"
            ),
            "stuu-dents i-ten suʰ-den wu-men thˢau-zend mou-ment shu-dent",
        )

    def test_pos_resolves_live_and_wind_for_both_dialects(self):
        tags = [("live", "JJ"), ("wind", "VB")]
        with patch("features.feliponetica.nltk.pos_tag", return_value=tags):
            self.assertEqual(
                convert_to_feliponetica_pollito("live wind"),
                "laiv waind",
            )
            self.assertEqual(
                convert_to_feliponetica("live wind"),
                "laiv waind",
            )

        tags = [("live", "VBP"), ("wind", "NN")]
        with patch("features.feliponetica.nltk.pos_tag", return_value=tags):
            self.assertEqual(
                convert_to_feliponetica_pollito("live wind"),
                "liv wind",
            )
            self.assertEqual(
                convert_to_feliponetica("live wind"),
                "liv wind",
            )

    def test_pollito_exceptions_are_case_insensitive(self):
        words = (
            "excited lunchbox received visual quiet calm veterinarians "
            "enthusiastically pronounce incomprehensible worcestershire "
            "choirs squirrel phenomena tomato tomatoes"
        )
        expected = (
            "ek-sai-ted lanch-baks rii-siivd vi-(shz)u-ol kua-yet kalm "
            "ve-tr-e-ne-rii-ens in-tuu-zii-a-stik-li prou-nauns "
            "in-kam-pre-jen-sa-bol wor-ses-tr-shai-r kua-yors sku-wrol "
            "fa-na-me-ma tou-mei-tou tou-mei-touz"
        )
        self.assertEqual(convert_to_feliponetica_pollito(words), expected)
        self.assertEqual(
            convert_to_feliponetica_pollito("LUNCHBOX TOMATOES"),
            "lanch-baks tou-mei-touz",
        )

    def test_pollito_contextual_sound_rules(self):
        self.assertEqual(
            convert_to_feliponetica_pollito("you few huge yule"),
            "yu fiu jiuch yuol",
        )
        self.assertEqual(
            convert_to_feliponetica_pollito(
                "students eaten sudden woman thousand moment"
            ),
            "stuu-dents ii-ten sa-den wu-men tau-zend mou-ment",
        )
        self.assertEqual(
            convert_to_feliponetica_pollito("today tonight tomorrow"),
            "tu-dei tu-nait tu-ma-rou",
        )
        self.assertEqual(
            convert_to_feliponetica_pollito("small fall all hungry"),
            "smal fal al jan-grii",
        )

    def test_word_api_fails_closed_when_no_key_is_configured(self):
        app.config.pop("FELIPONETICA_WORD_API_KEY", None)
        with patch.dict(os.environ, {"FELIPONETICA_WORD_API_KEY": ""}):
            response = self.client.post(
                "/api/feliponetica/word",
                headers={"Authorization": "Bearer anything"},
                json={"text": "hello"},
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json()["error"],
            "The Word transcription API is not configured.",
        )


if __name__ == "__main__":
    unittest.main()
