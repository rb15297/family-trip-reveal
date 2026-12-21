(function (root) {
  "use strict";

  var STORAGE_PREFIX = "tripReveal.";
  var QUESTION_COUNT = 13;

  var WORD_VARIANTS = {
    hte: "the",
    aligator: "alligator",
    bioluminacent: "bioluminescent",
    purto: "puerto",
    porto: "puerto",
  };

  var PHRASE_VARIANTS = {
    "sylvan lake": "sylvan",
    "lake sylvan": "sylvan",
    "bioluminescent bay": "bioluminescent bays",
    stuck: "it was stuck",
    dolphin: "dolphins",
    wildfire: "wildfires",
  };

  var ACCEPTED = {
    1: "postcard inn",
    2: "chimney tops trail",
    3: "cocoa beach",
    4: "hoover dam",
    5: "fire alarm in the middle of the night",
    6: "sylvan",
    7: "whale",
    8: "alligator",
    9: "bioluminescent bays",
    10: "it was stuck",
    11: "dolphins",
    12: "puerto rico",
    13: "wildfires",
  };

  function storage() {
    try {
      return root.sessionStorage;
    } catch (error) {
      return null;
    }
  }

  function storageGet(key) {
    var store = storage();
    if (!store) {
      return null;
    }
    return store.getItem(STORAGE_PREFIX + key);
  }

  function storageSet(key, value) {
    var store = storage();
    if (!store) {
      return;
    }
    store.setItem(STORAGE_PREFIX + key, value);
  }

  function clearTripReveal() {
    var store = storage();
    if (!store) {
      return;
    }
    var keys = [];
    for (var i = 0; i < store.length; i += 1) {
      var key = store.key(i);
      if (key && key.indexOf(STORAGE_PREFIX) === 0) {
        keys.push(key);
      }
    }
    keys.forEach(function (key) {
      store.removeItem(key);
    });
  }

  function hasSuccessfulGrade() {
    return storageGet("graded") === "true" && storageGet("passed") === "true";
  }

  function currentGrade() {
    if (storageGet("graded") === "true") {
      return { passed: storageGet("passed") === "true" };
    }
    return gradeAll();
  }

  function normalize(value) {
    var text = String(value == null ? "" : value)
      .toLowerCase()
      .replace(/[^\p{L}\p{N}\s]/gu, " ")
      .replace(/\s+/g, " ")
      .trim();

    if (!text) {
      return "";
    }

    text = text
      .split(" ")
      .map(function (word) {
        return WORD_VARIANTS[word] || word;
      })
      .join(" ");

    return PHRASE_VARIANTS[text] || text;
  }

  function isAccepted(questionNumber, value) {
    var expected = ACCEPTED[Number(questionNumber)];
    return Boolean(expected) && normalize(value) === expected;
  }

  function saveAnswer(questionNumber, rawValue) {
    var raw = String(rawValue == null ? "" : rawValue);
    var normalized = normalize(raw);
    storageSet("raw." + questionNumber, raw);
    storageSet("normalized." + questionNumber, normalized);
    return { raw: raw, normalized: normalized };
  }

  function readAnswer(questionNumber) {
    return {
      raw: storageGet("raw." + questionNumber) || "",
      normalized: storageGet("normalized." + questionNumber) || "",
    };
  }

  function gradeAll() {
    var results = [];
    var passed = true;

    for (var number = 1; number <= QUESTION_COUNT; number += 1) {
      var stored = readAnswer(number);
      var source = stored.raw || stored.normalized;
      var correct = isAccepted(number, source);
      results.push({
        question: number,
        raw: stored.raw,
        normalized: normalize(source),
        correct: correct,
      });
      if (!correct) {
        passed = false;
      }
    }

    storageSet("passed", passed ? "true" : "false");
    storageSet("graded", "true");
    return { passed: passed, results: results };
  }

  function hasAnswerText(value) {
    return String(value == null ? "" : value).trim().length > 0;
  }

  function choiceValue(button) {
    return String(
      button.getAttribute("data-choice") || button.textContent || ""
    ).trim();
  }

  function initQuestionPage() {
    var form = document.querySelector(".answer-form");
    var button = document.querySelector("button.btn.accent");
    var choices = form ? form.querySelectorAll(".choice") : [];
    if (!form || !button || choices.length === 0) {
      return;
    }

    var questionNumber = Number(
      form.getAttribute("data-question") || document.body.getAttribute("data-question")
    );
    var nextPage =
      form.getAttribute("data-next") || document.body.getAttribute("data-next") || "";

    if (!questionNumber) {
      return;
    }

    var selected = "";
    var stored = readAnswer(questionNumber);

    function markSelected(value) {
      selected = String(value == null ? "" : value).trim();
      for (var i = 0; i < choices.length; i += 1) {
        var isSelected = choiceValue(choices[i]) === selected;
        choices[i].classList.toggle("selected", isSelected);
        choices[i].setAttribute("aria-pressed", isSelected ? "true" : "false");
      }
    }

    function syncContinueState() {
      button.disabled = !hasAnswerText(selected);
    }

    function submitAnswer() {
      if (!hasAnswerText(selected)) {
        syncContinueState();
        if (choices[0]) {
          choices[0].focus();
        }
        return;
      }

      saveAnswer(questionNumber, selected);

      if (questionNumber === QUESTION_COUNT) {
        gradeAll();
        root.location.href = nextPage || "../result.html";
        return;
      }

      if (nextPage) {
        root.location.href = nextPage;
      }
    }

    if (stored.raw) {
      markSelected(stored.raw);
    } else {
      markSelected("");
    }

    syncContinueState();

    for (var i = 0; i < choices.length; i += 1) {
      choices[i].addEventListener("click", function (event) {
        markSelected(choiceValue(event.currentTarget));
        syncContinueState();
      });
    }

    button.addEventListener("click", submitAnswer);
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      submitAnswer();
    });
  }

  function bindRestartControls() {
    var controls = document.querySelectorAll("[data-restart]");
    for (var i = 0; i < controls.length; i += 1) {
      controls[i].addEventListener("click", function (event) {
        var target = event.currentTarget;
        var nextPage = target.getAttribute("data-restart") || "index.html";
        event.preventDefault();
        clearTripReveal();
        root.location.href = nextPage;
      });
    }
  }

  function initResultPage() {
    var status = document.getElementById("result-status");
    if (!status) {
      return;
    }

    var grade = currentGrade();
    var passPanel = document.getElementById("result-pass");
    var failPanel = document.getElementById("result-fail");

    bindRestartControls();

    if (grade.passed) {
      status.textContent = "All answers are correct.";
      if (passPanel) {
        passPanel.hidden = false;
      }
      if (failPanel) {
        failPanel.hidden = true;
      }
      root.location.replace("reveal.html");
      return;
    }

    status.textContent =
      "Some answers were not quite right. Try the questions again from the beginning.";
    if (passPanel) {
      passPanel.hidden = true;
    }
    if (failPanel) {
      failPanel.hidden = false;
    }
  }

  function initRevealPage() {
    if (!document.body || document.body.getAttribute("data-page") !== "reveal") {
      return;
    }

    var grade = gradeAll();
    if (!grade.passed || !hasSuccessfulGrade()) {
      root.location.replace("index.html");
      return;
    }

    bindRestartControls();

    var content = document.getElementById("reveal-content");
    if (content) {
      content.hidden = false;
    }
  }

  var api = {
    normalize: normalize,
    isAccepted: isAccepted,
    saveAnswer: saveAnswer,
    readAnswer: readAnswer,
    gradeAll: gradeAll,
    clearTripReveal: clearTripReveal,
    accepted: ACCEPTED,
  };

  root.TripReveal = api;

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", function () {
        initQuestionPage();
        initResultPage();
        initRevealPage();
      });
    } else {
      initQuestionPage();
      initResultPage();
      initRevealPage();
    }
  }
})(typeof window !== "undefined" ? window : globalThis);
