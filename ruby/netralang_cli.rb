#!/usr/bin/env ruby
# NetraLang Ruby CLI - Real implementation for GS Gahurire showcase
require 'json'
require 'optparse'

SUPPORTED_LANGUAGES = %w[en rw fr]

options = {
  language: nil,
  keywords: nil,
  voice: nil,
  save_language: false
}

parser = OptionParser.new do |opts|
  opts.banner = "Usage: netralang [options] [source_file]"
  opts.on("--language LANG", SUPPORTED_LANGUAGES, "Language (en, rw, fr)") { |l| options[:language] = l }
  opts.on("--keywords FILE", "JSON keyword mapping file") { |k| options[:keywords] = k }
  opts.on("--voice LANG", SUPPORTED_LANGUAGES, "Speak output") { |v| options[:voice] = v }
  opts.on("--save-language", "Save preferred language") { options[:save_language] = true }
  opts.on("-h", "--help", "Show help") { puts opts; exit }
end

begin
  parser.parse!
rescue OptionParser::InvalidArgument => e
  puts "Ikosa / Error: #{e.message}"
  exit 1
end

source_file = ARGV[0]

# If no file, start REPL
if source_file.nil?
  puts "NetraLang v0.1.0 (Ruby) - Murakaza neza!"
  puts "Andika 'sohoka' to exit"
  loop do
    print "netralang> "
    line = gets
    break if line.nil? || line.strip == 'sohoka'
    next if line.strip.empty?
    # Delegate to Python interpreter for now
    lang_flag = options[:language]? "--language #{options[:language]}" : ""
    # Simple eval - you will later replace with native Ruby interpreter
    File.write("/tmp/_netra_tmp.nl", line)
    system("python -m src.main #{lang_flag} /tmp/_netra_tmp.nl")
  end
  exit
end

# File mode
unless File.exist?(source_file)
  puts "Ikosa: File not found - #{source_file}"
  exit 1
end

# Build Python command (uses your working Python prototype)
cmd_parts = ["python", "-m", "src.main"]
cmd_parts += ["--language", options[:language]] if options[:language]
cmd_parts += ["--keywords", options[:keywords]] if options[:keywords]
cmd_parts += ["--voice", options[:voice]] if options[:voice]
cmd_parts += ["--save-language"] if options[:save_language]
cmd_parts << source_file

puts "Running: #{source_file} [#{options[:language] || 'en'}]..." if options[:language]

system(*cmd_parts)
