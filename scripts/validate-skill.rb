require 'yaml'

def validate_links(file)
  fenced = nil
  File.foreach(file, encoding: 'UTF-8').with_index(1) do |line, number|
    if (marker = line[/^\s*(\x60{3,}|~{3,})/, 1])
      if fenced.nil?
        fenced = marker
      elsif fenced[0] == marker[0] && marker.length >= fenced.length
        fenced = nil
      end
      next
    end
    next if fenced

    line.scan(/\]\(([^()\s]+)\)/).flatten.each do |target|
      next if target.match?(%r{\A(?:[a-z][a-z0-9+.-]*:|/|#)}i)

      path = target.split(/[?#]/, 2).first
      next if File.exist?(File.expand_path(path, File.dirname(file)))

      raise ArgumentError, "#{file}:#{number}: broken local link #{target}"
    end
  end
end

def validate_sources(file)
  validate_links(file)
  # One Markdown row per new adaptation: source repository, pinned revision, local license.
  lines = File.readlines(file, encoding: 'UTF-8')
  header = lines.index { |line| line.start_with?('| Репозиторий | Ревизия | Лицензия |') }
  rows = header ? lines.drop(header + 2).take_while { |line| line.start_with?('|') } : []
  raise ArgumentError, 'no pinned adaptation sources' if rows.empty?

  rows.each do |row|
    match = row.match(%r{^\|\s*\[[^\]]+\]\((https://github\.com/[^/\s)]+/[^/\s)]+)\)\s*\|\s*\[([a-f0-9]{40})\]\(\1/commit/\2\)\s*\|\s*\[[^\]]+\]\((licenses/[^/\s)]+)\)\s*\|})
    raise ArgumentError, "invalid revision or license reference: #{row.split('|')[1].strip}" unless match
    raise ArgumentError, "license must be a file: #{match[3]}" unless File.file?(File.join(File.dirname(file), match[3]))
  end
end

def validate_skill(dir)
  name = File.basename(dir)
  text = File.read(File.join(dir, 'SKILL.md'), encoding: 'UTF-8')
  frontmatter = text[/\A---\r?\n(.*?)^---\r?$(?:\n|\z)/m, 1]
  raise ArgumentError, 'missing frontmatter delimiters' unless frontmatter

  fields = YAML.safe_load(frontmatter)
  mapping = Psych.parse(frontmatter)&.root
  raise ArgumentError, 'frontmatter must be a YAML mapping' unless fields.is_a?(Hash) && mapping.is_a?(Psych::Nodes::Mapping)

  keys = mapping.children.each_slice(2).map do |key, _|
    raise ArgumentError, 'frontmatter keys must be scalar' unless key.is_a?(Psych::Nodes::Scalar)
    key.value
  end
  raise ArgumentError, 'duplicate YAML keys' unless keys.uniq == keys
  unless fields['name'] == name && name.match?(/\A[a-z0-9]+(?:-[a-z0-9]+)*\z/) && name.length <= 64
    raise ArgumentError, 'invalid skill name or directory mismatch'
  end

  description = fields['description']
  unless description.is_a?(String) && !description.strip.empty? && description.length <= 1024
    raise ArgumentError, 'description must be a nonempty string of at most 1024 characters'
  end

  Dir.glob(File.join(dir, '**', '*.md')).each { |file| validate_links(file) }
end

subject = ARGV.fetch(0)
begin
  if subject == '--sources'
    validate_sources(ARGV.fetch(1))
  elsif subject == '--links'
    ARGV.drop(1).each { |file| validate_links(file) }
  else
    validate_skill(subject)
  end
rescue SystemCallError, Psych::Exception, ArgumentError => error
  warn "#{subject}: #{error.message.lines.first.strip}"
  exit 1
end
