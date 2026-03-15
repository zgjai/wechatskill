"""Unit tests for scripts/originality_quality_gate.py"""

from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from originality_quality_gate import (
    normalize,
    split_sentences,
    split_paragraphs,
    char_ngrams,
    jaccard,
    sentence_reuse,
    heading_signature,
    stddev,
    coef_var,
    count_matches,
    token_density,
    lexical_diversity,
    sentence_token_ratio,
    template_sentence_ratio,
    short_paragraph_ratio,
    evaluate,
    SOURCE_TRACE_PATTERNS,
    AI_FILLER_PATTERNS,
    SCENE_TOKENS,
    COLLOQUIAL_TOKENS,
)


class TestNormalize:
    """Test normalize function."""
    
    def test_remove_spaces(self):
        assert normalize("Hello World") == "HelloWorld"
    
    def test_remove_tabs_newlines(self):
        assert normalize("Hello\tWorld\n") == "HelloWorld"
    
    def test_remove_multiple_spaces(self):
        assert normalize("Hello    World") == "HelloWorld"
    
    def test_chinese_text(self):
        assert normalize("你好 世界") == "你好世界"


class TestSplitSentences:
    """Test split_sentences function."""
    
    def test_chinese_punctuation(self):
        text = "第一句内容很长才可以用。第二句内容也要很长才行！第三句内容也很长才好？"
        sentences = split_sentences(text)
        assert len(sentences) == 3
    
    def test_english_punctuation(self):
        text = "First sentence here. Second sentence there! Third one is longer?"
        sentences = split_sentences(text)
        assert len(sentences) == 3
    
    def test_filter_short_sentences(self):
        text = "很长的句子会被保留下来。短。另一个很长的句子也会保留。"
        sentences = split_sentences(text)
        assert len(sentences) == 2


class TestSplitParagraphs:
    """Test split_paragraphs function."""
    
    def test_double_newline(self):
        text = "第一段\n\n第二段\n\n第三段"
        paras = split_paragraphs(text)
        assert len(paras) == 3
    
    def test_empty_lines(self):
        text = "段落一\n  \n  \n段落二"
        paras = split_paragraphs(text)
        assert len(paras) == 2


class TestCharNgrams:
    """Test char_ngrams function."""
    
    def test_basic_ngrams(self):
        text = "Hello"
        ngrams = char_ngrams(text, n=3)
        assert "Hel" in ngrams
        assert "ell" in ngrams
        assert "llo" in ngrams
    
    def test_chinese_ngrams(self):
        text = "你好世界"
        ngrams = char_ngrams(text, n=2)
        assert "你好" in ngrams
        assert "好世" in ngrams
        assert "世界" in ngrams
    
    def test_short_text(self):
        text = "Hi"
        ngrams = char_ngrams(text, n=5)
        assert ngrams == {"Hi"}


class TestJaccard:
    """Test jaccard similarity function."""
    
    def test_identical_sets(self):
        a = {"a", "b", "c"}
        b = {"a", "b", "c"}
        assert jaccard(a, b) == 1.0
    
    def test_no_overlap(self):
        a = {"a", "b"}
        b = {"c", "d"}
        assert jaccard(a, b) == 0.0
    
    def test_partial_overlap(self):
        a = {"a", "b", "c"}
        b = {"b", "c", "d"}
        result = jaccard(a, b)
        assert 0 < result < 1
    
    def test_empty_sets(self):
        assert jaccard(set(), set()) == 0.0


class TestSentenceReuse:
    """Test sentence_reuse function."""
    
    def test_high_reuse(self):
        article = ["这是一个测试句子", "另一个测试句子"]
        source = ["这是一个测试句子", "完全不同的句子"]
        reuse, novel = sentence_reuse(article, source)
        assert reuse > 0
    
    def test_no_reuse(self):
        article = ["完全原创的句子内容在这里", "完全原创的另一个句子内容"]
        source = ["完全不同的句子内容很不同", "另一个不同句子也很不同"]
        reuse, novel = sentence_reuse(article, source)
        assert novel > 0  # Should have novel sentences


class TestHeadingSignature:
    """Test heading_signature function."""
    
    def test_markdown_headings(self):
        text = "## 第一章\n内容\n### 第二章\n内容"
        sig = heading_signature(text)
        assert "第一章" in sig
        assert "第二章" in sig
    
    def test_numbered_headings(self):
        text = "一、引言\n内容\n二、正文"
        sig = heading_signature(text)
        assert "一、引言" in sig
        assert "二、正文" in sig


class TestStddev:
    """Test stddev function."""
    
    def test_basic_stddev(self):
        values = [2, 4, 6, 8]
        result = stddev(values)
        assert result > 0
    
    def test_no_variation(self):
        values = [5, 5, 5, 5]
        result = stddev(values)
        assert result == 0
    
    def test_empty_list(self):
        result = stddev([])
        assert result == 0


class TestCoefVar:
    """Test coefficient of variation."""
    
    def test_basic_cv(self):
        values = [10, 20, 30]
        result = coef_var(values)
        assert result > 0
    
    def test_zero_mean(self):
        values = [0, 0, 0]
        result = coef_var(values)
        assert result == 0
    
    def test_empty_list(self):
        result = coef_var([])
        assert result == 0


class TestCountMatches:
    """Test count_matches function."""
    
    def test_source_trace_patterns(self):
        text = "引用原文如下：这是内容"
        count = count_matches(SOURCE_TRACE_PATTERNS, text)
        assert count > 0
    
    def test_ai_filler_patterns(self):
        text = "首先，我们需要了解。其次，需要注意。"
        count = count_matches(AI_FILLER_PATTERNS, text)
        assert count >= 2
    
    def test_no_matches(self):
        text = "普通的文本内容"
        count = count_matches(["不存在的模式"], text)
        assert count == 0


class TestTokenDensity:
    """Test token_density function."""
    
    def test_basic_density(self):
        text = "今天天气很好，今天心情也好"
        density = token_density(text, SCENE_TOKENS)
        assert density > 0
    
    def test_no_tokens(self):
        text = "没有场景词汇的文本"
        density = token_density(text, ["不存在"])
        assert density == 0


class TestLexicalDiversity:
    """Test lexical_diversity function."""
    
    def test_high_diversity(self):
        text = "每个字都不同abcdefg"
        div = lexical_diversity(text)
        assert div > 0.5
    
    def test_low_diversity(self):
        text = "aaaaaaaaaa"
        div = lexical_diversity(text)
        assert div < 0.5
    
    def test_empty_text(self):
        div = lexical_diversity("")
        assert div == 0


class TestSentenceTokenRatio:
    """Test sentence_token_ratio function."""
    
    def test_with_colloquial_tokens(self):
        sentences = ["你可能不知道", "另一句话", "你会发现问题"]
        ratio = sentence_token_ratio(sentences, COLLOQUIAL_TOKENS)
        assert ratio > 0


class TestTemplateSentenceRatio:
    """Test template_sentence_ratio function."""
    
    def test_template_detection(self):
        sentences = ["首先我们需要分析", "其次要考虑问题", "最后得出结论"]
        ratio = template_sentence_ratio(sentences)
        assert ratio > 0.5
    
    def test_no_templates(self):
        sentences = ["普通句子一", "普通句子二"]
        ratio = template_sentence_ratio(sentences)
        assert ratio == 0


class TestShortParagraphRatio:
    """Test short_paragraph_ratio function."""
    
    def test_short_paragraphs(self):
        paragraphs = [
            "短段一",
            "这是一个很长的段落包含了很多内容需要足够长",
            "短段二",
            "这是另一个很长的段落也包含了很多内容需要足够长"
        ]
        ratio = short_paragraph_ratio(paragraphs)
        assert 0 < ratio < 1  # Should have some but not all short paragraphs


class TestEvaluate:
    """Test evaluate function (integration test)."""
    
    def test_original_article(self):
        article = """
# 测试文章

这是一篇原创文章。我认为这个观点很重要。

## 第一部分

今天在地铁上看见一个有趣的场景。你可能也遇到过类似的情况。
我当时很震惊，心里想着这件事情的意义。

## 第二部分

讲真，这个问题需要认真思考。换句话说，我们要深入分析。
不是简单的对错问题，而是需要全面考虑。
        """
        sources = ["这是完全不同的源文本内容"]
        
        metrics = evaluate(
            article=article,
            sources=sources,
            min_originality=50.0,
            max_ai=50.0,
            min_humanity=30.0,
            strict_trace=False
        )
        
        assert metrics.originality_score >= 0
        assert metrics.ai_tone_score >= 0
        assert metrics.humanity_score >= 0
        assert metrics.domain_label in ["academic", "narrative", "general"]
        assert metrics.ai_risk_level in ["low", "medium", "high"]
    
    def test_copied_article(self):
        source_text = "这是源文本内容，包含了很多信息。"
        article = source_text  # Exact copy
        
        metrics = evaluate(
            article=article,
            sources=[source_text],
            min_originality=70.0,
            max_ai=30.0,
            min_humanity=60.0,
            strict_trace=False
        )
        
        # Should have low originality
        assert metrics.originality_score < 70
    
    def test_source_trace_detection(self):
        article = "引用原文：这是引用的内容。"
        sources = []
        
        metrics = evaluate(
            article=article,
            sources=sources,
            min_originality=70.0,
            max_ai=30.0,
            min_humanity=60.0,
            strict_trace=True
        )
        
        assert metrics.source_trace_hits > 0
        assert metrics.originality_score == 0  # strict_trace
    
    def test_ai_filler_detection(self):
        article = """
首先，我们需要了解问题。
其次，要分析原因。
最后，得出结论。
值得注意的是，这个问题很复杂。
综上所述，我们需要深入研究。
        """
        sources = []
        
        metrics = evaluate(
            article=article,
            sources=sources,
            min_originality=50.0,
            max_ai=50.0,
            min_humanity=30.0,
            strict_trace=False
        )
        
        assert metrics.ai_filler_hits > 0
        assert metrics.ai_tone_score > 30  # Should detect high AI tone
